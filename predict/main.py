import os
import argparse
import torch
import torch.nn as nn
import dgl

from torch.optim.lr_scheduler import StepLR
from dgl.dataloading import GraphDataLoader
from sklearn.metrics import r2_score
from model import MODELS, PAPER_BATCH, build_model
from designs import TRAIN_DESIGNS, TEST_DESIGNS


def add_model_args(parser):
    parser.add_argument("-m", "--model", choices=sorted(MODELS), default='paraformer',
                        help="ParaFormer, or the HGNN or GNN baseline of the paper")
    parser.add_argument("-d", "--device", type=int, default=0, help="GPU number, used if cuda is available")
    parser.add_argument("--dataset", type=str, default='./dataset', help="dataset path")
    parser.add_argument("--in_net_feat", type=int, default=9, help="number of input net features")
    parser.add_argument("--in_pin_feat", type=int, default=6, help="number of input pin features")
    parser.add_argument("--hidden_feat", type=int, default=16, help="number of hidden features")


def parse_args(parser):
    args = parser.parse_args()
    args.device = f'cuda:{args.device}' if torch.cuda.is_available() else 'cpu'
    return args


def load_dataset(data_path, design_list):
    """List of (graph, net label); label columns are [wire C, wire R]."""
    dataset = []
    for design in design_list:
        design_path = os.path.join(data_path, design)
        for option in sorted(os.listdir(design_path)):
            graphs, label_dict = dgl.load_graphs(os.path.join(design_path, option, 'graph.bin'))
            dataset.append((graphs[0], label_dict['net']))
    return dataset


def collate_fn(batch):
    graphs, net_labels = zip(*batch)
    return dgl.batch(graphs), torch.cat(net_labels)


def grad_norm(model, losses, gamma=1.5):
    """Balances the task losses by their gradient norms (GradNorm) and returns the total loss.

    The loss L_i of a task is scaled by (mean_j |G_j| / |G_i|) ** gamma, where G_i is the gradient
    of L_i, so that the task with the larger gradient is slowed down. The scale depends only on the
    gradients of the current step. Eq. 5 of the paper is printed incorrectly (inverse ratio, multiplied
    to the previous weight); see the README.
    """
    norms = []
    for loss in losses:
        grads = torch.autograd.grad(loss, model.parameters(), retain_graph=True, allow_unused=True)
        norms.append(torch.norm(torch.stack([torch.norm(g, 2) for g in grads if g is not None]), 2))
    norms = torch.stack(norms)

    return sum(loss * (norms.mean() / (norm + 1e-6)) ** gamma for loss, norm in zip(losses, norms))


def evaluate(args, model, loader, criterion):
    model.eval()
    total_loss, preds, labels = 0.0, [], []
    with torch.no_grad():
        for graph, label in loader:
            graph, label = graph.to(args.device), label.to(args.device)
            res_pred, cap_pred = model(graph)
            pred = torch.stack([cap_pred, res_pred], dim=-1)
            total_loss += criterion(pred, label).item()
            preds.append(pred.cpu())
            labels.append(label.cpu())

    pred, label = torch.cat(preds).numpy(), torch.cat(labels).numpy()
    return total_loss / len(loader), r2_score(label[:, 0], pred[:, 0]), r2_score(label[:, 1], pred[:, 1])


def save_checkpoint(path, epoch, model, optimizer, scheduler):
    torch.save({'epoch': epoch,
                'model_state_dict': model.state_dict(),
                'optimizer_state_dict': optimizer.state_dict(),
                'scheduler_state_dict': scheduler.state_dict()}, path)
    print('saved model to', path)


def train(args, model, train_loader, test_loader):
    criterion = nn.MSELoss()
    optimizer = torch.optim.Adam(model.parameters(), weight_decay=args.weight_decay, lr=args.lr)
    scheduler = StepLR(optimizer=optimizer, step_size=20, gamma=0.9)

    if args.start_epoch != 0:
        checkpoint = torch.load(f'{args.checkpoint}/{args.start_epoch}_epochs.pth', map_location=args.device)
        model.load_state_dict(checkpoint['model_state_dict'])
        optimizer.load_state_dict(checkpoint['optimizer_state_dict'])
        scheduler.load_state_dict(checkpoint['scheduler_state_dict'])
        print(f'\nLoaded checkpoint from epoch {args.start_epoch}.\n')

    best_cap_r2, best_res_r2 = 0.0, 0.0

    for e in range(args.start_epoch, args.epoch):
        model.train()
        total_loss = 0.0

        for graph, label in train_loader:
            optimizer.zero_grad()
            graph, label = graph.to(args.device), label.to(args.device)
            res_pred, cap_pred = model(graph)

            if args.gradnorm:
                loss = grad_norm(model, [criterion(res_pred, label[:, 1]), criterion(cap_pred, label[:, 0])])
            else:
                loss = criterion(torch.stack([cap_pred, res_pred], dim=-1), label)

            total_loss += loss.item()
            loss.backward()
            optimizer.step()

        scheduler.step()
        torch.cuda.empty_cache()

        if (e + 1) % 10 == 0:
            test_loss, cap_r2, res_r2 = evaluate(args, model, test_loader, criterion)

            # The checkpoint with the highest R2 sum on the test designs is kept as best.pth.
            if best_cap_r2 + best_res_r2 < cap_r2 + res_r2:
                best_cap_r2, best_res_r2 = cap_r2, res_r2
                save_checkpoint(f'{args.checkpoint}/best.pth', e, model, optimizer, scheduler)
            save_checkpoint(f'{args.checkpoint}/{e + 1}_epochs.pth', e, model, optimizer, scheduler)

            log = (f'Epoch {e + 1:05d}\nTrain loss {total_loss / len(train_loader):.2f}\nTest loss {test_loss:.2f}\n'
                   f'r2 cap / res {cap_r2:1.5f} / {res_r2:1.5f}\n'
                   f'Best r2 cap / res {best_cap_r2:1.5f} / {best_res_r2:1.5f}\n')
            print(log)
            with open(args.log + '/log.txt', 'a') as log_f:
                log_f.write(log + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    add_model_args(parser)
    parser.add_argument("-e", "--epoch", type=int, default=100, help="number of train epochs")
    parser.add_argument("-b", "--batch", type=int,
                        help="number of graphs in a single batch (default: ParaFormer 2, HGNN and GNN 4)")
    parser.add_argument("-r", "--run_num", type=int, default=0, help="training run number")
    parser.add_argument("-s", "--start_epoch", type=int, default=0, help="resume from this epoch (multiple of 10)")
    parser.add_argument("--lr", type=float, default=0.001, help="learning rate")
    parser.add_argument("--weight_decay", type=float, default=0.001, help="weight decay")
    parser.add_argument("--checkpoint", type=str, default='./checkpoint', help="checkpoint path")
    parser.add_argument("--log", type=str, default='./log', help="logging path")
    parser.add_argument("--num_workers", type=int, default=1, help="number of data loader workers")
    parser.add_argument("--gradnorm", action='store_true', help="balance the R and C losses with GradNorm")
    args = parse_args(parser)
    args.batch = args.batch or PAPER_BATCH[args.model]

    run = f"{args.model}{'_grad' if args.gradnorm else ''}/run_{args.run_num}"
    args.checkpoint = os.path.join(args.checkpoint, run)
    args.log = os.path.join(args.log, run)
    os.makedirs(args.checkpoint, exist_ok=True)
    os.makedirs(args.log, exist_ok=True)

    train_loader = GraphDataLoader(load_dataset(args.dataset, TRAIN_DESIGNS), batch_size=args.batch, shuffle=True,
                                   num_workers=args.num_workers, collate_fn=collate_fn)
    test_loader = GraphDataLoader(load_dataset(args.dataset, TEST_DESIGNS), batch_size=args.batch, shuffle=False,
                                  num_workers=args.num_workers, collate_fn=collate_fn)

    model = build_model(args)
    train(args, model, train_loader, test_loader)
