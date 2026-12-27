"""ML baseline of the paper (XGBoost): the 9 net features of each net node, without the graph.

Trains one XGBoost regressor on every P&R result of the training designs, then predicts the wire R and C of every
net of each P&R result of each design. The predictions are saved like test.py does, to
<save_path>/<design>/<option>.csv, so the SPEF writer and the timing analysis treat them the same way.
"""
import os
import argparse
import time
import numpy as np
import pandas as pd
import dgl
import xgboost as xgb
from sklearn.metrics import r2_score

from designs import TRAIN_DESIGNS, TEST_DESIGNS, print_averages


def load_options(dataset, design):
    """(option, net features, net labels [wire C, wire R]) of every P&R result of a design."""
    for option in sorted(os.listdir(os.path.join(dataset, design))):
        graphs, label_dict = dgl.load_graphs(os.path.join(dataset, design, option, 'graph.bin'))
        yield option, graphs[0].ndata['feat']['net'].numpy(), label_dict['net'].numpy()


def main(args):
    features, labels = zip(*[(feat, label) for design in TRAIN_DESIGNS
                             for _, feat, label in load_options(args.dataset, design)])
    model = xgb.XGBRegressor(objective='reg:squarederror', learning_rate=0.1, n_estimators=100, max_depth=5,
                             random_state=42, n_jobs=args.num_workers)
    model.fit(np.concatenate(features), np.concatenate(labels))

    print('design\tR2 res\tR2 cap\truntime (s)')
    rows = {}
    for design in args.designs:
        save_path = os.path.join(args.save_path, design)
        os.makedirs(save_path, exist_ok=True)
        total_time, preds, golden = 0.0, [], []
        options = list(load_options(args.dataset, design))
        for option, feat, label in options:
            start_time = time.time()
            pred = model.predict(feat)
            total_time += time.time() - start_time

            pred_csv = pd.read_csv(os.path.join(args.dataset, design, option, 'net_index.csv'), index_col='name')
            pred_csv['cap'] = pred[:, 0]
            pred_csv['res'] = pred[:, 1]
            pred_csv['cap_golden'] = label[:, 0]
            pred_csv['res_golden'] = label[:, 1]
            pred_csv.to_csv(os.path.join(save_path, option + '.csv'))
            preds.append(pred)
            golden.append(label)

        pred, label = np.concatenate(preds), np.concatenate(golden)
        rows[design] = (r2_score(label[:, 1], pred[:, 1]), r2_score(label[:, 0], pred[:, 0]), total_time / len(options))
        print(f"{design}\t{rows[design][0]:1.4f}\t{rows[design][1]:1.4f}\t{rows[design][2]:.4f}")

    print_averages(rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", type=str, default='./dataset', help="dataset path")
    parser.add_argument("-s", "--save_path", type=str, required=True, help="directory for the predicted RC")
    parser.add_argument("--designs", nargs='+', default=TRAIN_DESIGNS + TEST_DESIGNS)
    parser.add_argument("--num_workers", type=int, default=8, help="XGBoost threads")
    main(parser.parse_args())
