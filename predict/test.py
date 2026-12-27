import os
import argparse
import time
import numpy as np
import pandas as pd
import torch
import dgl

from sklearn.metrics import r2_score
from main import TRAIN_DESIGNS, TEST_DESIGNS, add_model_args, parse_args
from model import build_model
from designs import print_averages


def test(args, model):
    """Predicts the wire R and C of every net of each P&R result of each design.

    The prediction is saved to <save_path>/<design>/<option>.csv, with capacitance in fF and
    resistance in ohm.
    """
    print('design\tR2 res\tR2 cap\truntime (s)')
    rows = {}

    for design in args.designs:
        design_path = os.path.join(args.dataset, design)
        save_path = os.path.join(args.save_path, design)
        os.makedirs(save_path, exist_ok=True)

        option_list = sorted(os.listdir(design_path))
        total_time, preds, labels = 0.0, [], []

        for option in option_list:
            graphs, label_dict = dgl.load_graphs(os.path.join(design_path, option, 'graph.bin'))
            label = label_dict['net'].numpy()

            start_time = time.time()
            with torch.no_grad():
                res_pred, cap_pred = model(graphs[0].to(args.device))
            pred = torch.stack([cap_pred, res_pred], dim=-1).cpu().numpy()
            total_time += time.time() - start_time

            pred_csv = pd.read_csv(os.path.join(design_path, option, 'net_index.csv'), index_col='name')
            pred_csv['cap'] = pred[:, 0]
            pred_csv['res'] = pred[:, 1]
            pred_csv['cap_golden'] = label[:, 0]
            pred_csv['res_golden'] = label[:, 1]
            pred_csv.to_csv(os.path.join(save_path, option + '.csv'))

            preds.append(pred)
            labels.append(label)

        pred, label = np.concatenate(preds), np.concatenate(labels)
        rows[design] = (r2_score(label[:, 1], pred[:, 1]), r2_score(label[:, 0], pred[:, 0]), total_time / len(option_list))
        print(f"{design}\t{rows[design][0]:1.4f}\t{rows[design][1]:1.4f}\t{rows[design][2]:.4f}")

    print_averages(rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    add_model_args(parser)
    parser.add_argument("-c", "--checkpoint", type=str, required=True, help="trained model (.pth)")
    parser.add_argument("-s", "--save_path", type=str, required=True, help="directory for the predicted RC")
    parser.add_argument("--designs", nargs='+', default=TRAIN_DESIGNS + TEST_DESIGNS)
    args = parse_args(parser)

    model = build_model(args)
    model.load_state_dict(torch.load(args.checkpoint, map_location=args.device)['model_state_dict'])
    model.eval()
    test(args, model)
