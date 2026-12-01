"""Wire modeling: writes the predicted RC of every net as a SPEF file for the STA tool.

Every net becomes a star-shaped RC tree. The driver pin and the sink pins are connected to a
virtual Steiner point (<net>:1) at the center of the net bounding box. The predicted R and C are
divided over these segments in proportion to the Manhattan distance between the pin and the
Steiner point (Eq. 6-7 of the paper), and the C of a segment is split evenly between its two ends.
"""
import os
import argparse
import numpy as np
import pandas as pd
from multiprocessing import Pool

HEADER = '''*SPEF "IEEE 1481-1998"
*DESIGN "{design}"
*DATE "Mon Jan  11 00:00:00 2024"
*VENDOR "Cadence Design Systems, Inc."
*PROGRAM "Innovus"
*VERSION "21.16-s078_1"
*DESIGN_FLOW "PIN_CAP NONE" "NAME_SCOPE LOCAL"
*DIVIDER /
*DELIMITER :
*BUS_DELIMITER []
*T_UNIT 1 NS
*C_UNIT 1 PF
*R_UNIT 1 OHM
*L_UNIT 1 HENRY

// MMMC spef file for corner 'default_rc_corner'

'''


def make_spef(data_dir, pred_csv, spef_path, design):
    """data_dir: extracted features of one P&R result (connection.csv, net_feature.csv, pin_feature.csv)."""
    connection = pd.read_csv(os.path.join(data_dir, 'connection.csv'))
    net_feature = pd.read_csv(os.path.join(data_dir, 'net_feature.csv'), index_col='name')
    pin_xy = pd.read_csv(os.path.join(data_dir, 'pin_feature.csv'), index_col='name')[['x', 'y']]

    # Manhattan distance of every pin to the Steiner point of its net.
    steiner = pd.DataFrame({'x': (net_feature['lx'] + net_feature['ux']) / 2,
                            'y': (net_feature['ly'] + net_feature['uy']) / 2})
    driver_dist = ((net_feature['pin_lx'] - steiner['x']).abs() + (net_feature['pin_ly'] - steiner['y']).abs()).to_dict()
    connection['dist'] = np.abs(pin_xy.reindex(connection['pin']).to_numpy()
                                - steiner.reindex(connection['net']).to_numpy()).sum(axis=1)

    pin = connection["pin"].str.rsplit('/', n=1)
    connection["pin"] = pin.str[0] + ':' + pin.str[1]       # <instance>/<pin> -> <instance>:<pin>

    sinks = connection[connection["direction"] == "in"].groupby('net')
    in_pins_in_net = sinks['pin'].apply(list).to_dict()
    sink_dist_in_net = sinks['dist'].apply(list).to_dict()
    out_pin_in_net = connection[connection["direction"] == "out"].set_index('net')['pin'].to_dict()

    pred = pd.read_csv(pred_csv, usecols=['name', 'cap', 'res']).set_index('name')
    net_capacitances = pred['cap'].to_dict()    # fF
    net_resistances = pred['res'].to_dict()     # ohm

    lines = [HEADER.format(design=design)]
    for net, in_pins in in_pins_in_net.items():
        if net not in net_capacitances:     # not a node of the graph (e.g. no post-route label)
            continue
        net_cap = round(net_capacitances[net] * 0.001, 10)
        net_res = round(net_resistances[net], 5)

        # Share of every segment, driver first.
        dist = np.array([driver_dist.get(net, np.nan)] + sink_dist_in_net[net])
        if not np.isfinite(dist).all() or dist.sum() == 0:
            dist = np.ones(len(dist))       # a pin location is missing, or every pin is on the Steiner point
        seg_cap = (net_cap * dist / dist.sum()).tolist()
        seg_res = (net_res * dist / dist.sum()).tolist()
        # A net without a driver pin (driven by a port) starts from the node <net>:0.
        out_pin = out_pin_in_net.get(net, f'{net}:0')

        conn = ['*CONN\n']
        if net in out_pin_in_net:
            conn.append(f'*I {out_pin} O \n')
        cap = ['*CAP\n', f'1 {out_pin} {seg_cap[0] / 2}\n', f'2 {net}:1 {net_cap / 2}\n']
        res = ['*RES\n', f'1 {out_pin} {net}:1 {seg_res[0]}\n']
        for i, in_pin in enumerate(in_pins, start=1):
            conn.append(f'*I {in_pin} I\n')
            cap.append(f'{i + 2} {in_pin} {seg_cap[i] / 2}\n')
            res.append(f'{i + 1} {net}:1 {in_pin} {seg_res[i]}\n')

        lines += [f'*D_NET {net} {net_cap}\n\n'] + conn + ['\n'] + cap + ['\n'] + res + ['*END\n\n']

    with open(spef_path, 'w') as file:
        file.writelines(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data_dir", type=str, required=True, help="directory of the extracted features")
    parser.add_argument("--pred_dir", type=str, required=True, help="predicted RC (save_path of predict/test.py)")
    parser.add_argument("--name", type=str, help="SPEF file name (default: name of pred_dir)")
    parser.add_argument("--num_workers", type=int, default=8)
    args = parser.parse_args()
    name = args.name or os.path.basename(os.path.normpath(args.pred_dir))

    tasks = []
    for design in sorted(os.listdir(args.pred_dir)):
        for pred_csv in sorted(os.listdir(os.path.join(args.pred_dir, design))):
            target_dir = os.path.join(args.data_dir, design, pred_csv[:-len('.csv')])
            spef_path = os.path.join(target_dir, name + '.spef')
            if os.path.isfile(spef_path):
                print(f"{spef_path} already exists.")
                continue
            tasks.append((target_dir, os.path.join(args.pred_dir, design, pred_csv), spef_path, design))

    with Pool(processes=args.num_workers) as pool:
        pool.starmap(make_spef, tasks)
