"""Compares the timing and power analysis of a predicted SPEF with the post-route one (sta/main.py outputs).

Prints the R2 score of the wire delay and of the cell delay, and the MAPE (%) of the total power per design.
"""
import os
import argparse
import numpy as np
import pandas as pd
from sklearn.metrics import r2_score


def max_delay(arcs):
    """Delay of each timing arc: latest arrival at its end pin - earliest arrival at its start pin."""
    return np.maximum(arcs["toMaxRise"], arcs["toMaxFall"]) - np.minimum(arcs["fromMaxRise"], arcs["fromMaxFall"])


def plot(golden, pred, title, path):
    import matplotlib.pyplot as plt

    min_val, max_val = golden.min(), golden.max()
    error = (max_val - min_val) * 0.05
    plt.scatter(golden, pred, s=0.5)
    plt.title(title)
    plt.xlabel('Actual')
    plt.ylabel('Prediction')
    plt.plot([min_val, max_val], [min_val, max_val], 'k-', lw=2)
    plt.plot([min_val, max_val], [min_val + error, max_val + error], 'r--', lw=1)
    plt.plot([min_val, max_val], [min_val - error, max_val - error], 'r--', lw=1)
    plt.savefig(path, dpi=96)
    plt.clf()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data_dir", type=str, required=True, help="directory of the extracted features")
    parser.add_argument("--prediction", type=str, required=True, help="SPEF name of the prediction")
    parser.add_argument("--golden", type=str, default='route', help="SPEF name of the reference")
    parser.add_argument("--designs", nargs='+', help="designs to compare (default: all)")
    parser.add_argument("--plot_dir", type=str, help="save actual-vs-predicted delay plots here")
    args = parser.parse_args()

    print('design\tR2 wire delay\tR2 cell delay\tMAPE power (%)')
    for design in args.designs or sorted(os.listdir(args.data_dir)):
        r2 = {"wire_delay": [], "cell_delay": []}
        num_arcs = {"wire_delay": [], "cell_delay": []}
        pred_powers, golden_powers = [], []

        for option in sorted(os.listdir(os.path.join(args.data_dir, design))):
            target_dir = os.path.join(args.data_dir, design, option)

            pred_powers.append(pd.read_csv(f"{target_dir}/{args.prediction}_power.csv")["total_power"][0])
            golden_powers.append(pd.read_csv(f"{target_dir}/{args.golden}_power.csv")["total_power"][0])

            for arc_type in r2:
                pred = pd.read_csv(f"{target_dir}/{args.prediction}_{arc_type}.csv")
                golden = pd.read_csv(f"{target_dir}/{args.golden}_{arc_type}.csv")
                if len(pred) != len(golden):
                    continue

                r2[arc_type].append(r2_score(max_delay(golden), max_delay(pred)))
                num_arcs[arc_type].append(len(pred))

                if args.plot_dir:
                    os.makedirs(os.path.join(args.plot_dir, design), exist_ok=True)
                    plot(max_delay(golden), max_delay(pred), arc_type,
                         os.path.join(args.plot_dir, design, f'{option}_{arc_type}.png'))

        # R2 is averaged over the P&R results of the design, weighted by their number of timing arcs.
        wire_delay = np.average(r2["wire_delay"], weights=num_arcs["wire_delay"])
        cell_delay = np.average(r2["cell_delay"], weights=num_arcs["cell_delay"])
        pred_powers, golden_powers = np.array(pred_powers), np.array(golden_powers)
        power = np.mean(np.abs(pred_powers - golden_powers) / np.abs(golden_powers + 1e-9)) * 100

        print(f"{design}\t{wire_delay:.4f}\t{cell_delay:.4f}\t{power:.2f}")
