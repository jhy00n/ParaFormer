"""Builds the graph dataset from the features extracted by extract/main.py.

For every <path>/<design>/<option>/ it writes the heterogeneous pin/net graph to
<out>/dataset/<design>/<option>/graph.bin, and a net_index.csv next to it that maps the net nodes
back to the net names.
"""
import os
import argparse
import numpy as np
import pandas as pd
import torch
import dgl
from multiprocessing import Pool

# Table 1 of the paper. The net R, C and wirelength are the pre-route estimates of the P&R tool.
NET_FEATURES = ['lx', 'ly', 'ux', 'uy', 'area', 'num_fanout', 'wire_max_cap_rise', 'wire_max_resistance', 'wire_length']
SINK_PIN_FEATURES = ['x', 'y', 'max_cap_rise', 'max_cap_fall', 'min_cap_rise', 'min_cap_fall']
DRIVER_PIN_FEATURES = ['pin_lx', 'pin_ly', 'pin_max_cap_rise', 'pin_max_cap_fall', 'pin_min_cap_rise', 'pin_min_cap_fall']
NET_LABELS = ['wire_max_cap_rise', 'wire_max_resistance']      # post-route wire C (fF) and R (ohm)


def both_ways(src, dst):
    src, dst = np.asarray(src, dtype=np.int64), np.asarray(dst, dtype=np.int64)
    return torch.from_numpy(np.concatenate([src, dst])), torch.from_numpy(np.concatenate([dst, src]))


def build_graph(path):
    """Returns (heterogeneous graph, net labels, net names)."""
    net_csv = pd.read_csv(os.path.join(path, 'net_feature.csv'), index_col='name')
    pin_csv = pd.read_csv(os.path.join(path, 'pin_feature.csv'), index_col='name')
    label_csv = pd.read_csv(os.path.join(path, 'net_label.csv'), index_col='name')
    connect = pd.read_csv(os.path.join(path, 'connection.csv')).dropna()

    # Net nodes: the nets that are connected to a pin and have a post-route label.
    net_csv = net_csv[net_csv.index.isin(connect['net']) & net_csv.index.isin(label_csv.index)]
    # Pin nodes: the sink (cell input) pins, followed by the driver pin of every net.
    pin_csv = pin_csv[pin_csv.index.isin(connect['pin'])]
    num_nets, num_sinks = len(net_csv), len(pin_csv)
    net_id = pd.Series(np.arange(num_nets), index=net_csv.index)
    sink_id = pd.Series(np.arange(num_sinks), index=pin_csv.index)

    connect = connect[connect['net'].isin(net_csv.index)]
    connect = connect.assign(cell=connect['pin'].str.rsplit('/', n=1).str[0], net_id=connect['net'].map(net_id))
    sink = connect[(connect['direction'] == 'in') & connect['pin'].isin(pin_csv.index)]
    sink = sink.assign(pin_id=sink['pin'].map(sink_id))
    driver = connect[connect['direction'] == 'out']
    driver = driver.assign(pin_id=num_sinks + driver['net_id'])

    # Every (input pin, output pin) pair of a cell, with the nets they are connected to.
    arc = sink.merge(driver, on='cell', suffixes=('_in', '_out'))

    net_to_pin = (torch.from_numpy(np.concatenate([sink['net_id'], driver['net_id']]).astype(np.int64)),
                  torch.from_numpy(np.concatenate([sink['pin_id'], driver['pin_id']]).astype(np.int64)))
    graph = dgl.heterograph({
        ('net', 'nwp', 'pin'): net_to_pin,
        ('pin', 'pwn', 'net'): net_to_pin[::-1],
        ('pin', 'pcp', 'pin'): both_ways(arc['pin_id_in'], arc['pin_id_out']),
    }, num_nodes_dict={'net': num_nets, 'pin': num_sinks + num_nets})
    net_feat = torch.tensor(net_csv[NET_FEATURES].values, dtype=torch.float)
    pin_feat = np.concatenate([pin_csv[SINK_PIN_FEATURES].values, net_csv[DRIVER_PIN_FEATURES].fillna(0).values])
    graph.ndata['feat'] = {'net': net_feat, 'pin': torch.tensor(pin_feat, dtype=torch.float)}

    label = torch.tensor(label_csv.loc[net_csv.index, NET_LABELS].values, dtype=torch.float)
    return graph, label, net_csv.index


def save_graph(args):
    path, out, design, option = args
    save_dir = os.path.join(out, 'dataset', design, option)
    if os.path.isfile(os.path.join(save_dir, 'graph.bin')):
        return

    print(path)
    graph, label, net_names = build_graph(path)
    for nan_feat in [ntype for ntype, feat in graph.ndata['feat'].items() if torch.isnan(feat).any()]:
        print(f'{design} {option}: {nan_feat} feature has NaN')

    os.makedirs(save_dir, exist_ok=True)
    pd.DataFrame(index=net_names).to_csv(os.path.join(save_dir, 'net_index.csv'))
    dgl.save_graphs(os.path.join(save_dir, 'graph.bin'), graph, {'net': label})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("-p", "--path", type=str, required=True, help="directory of the extracted features")
    parser.add_argument("-d", "--design", nargs='+', help="designs to convert (default: all)")
    parser.add_argument("-o", "--out", type=str, default='.', help="output directory")
    parser.add_argument("--num_workers", type=int, default=8)
    args = parser.parse_args()

    tasks = [(os.path.join(args.path, design, option), args.out, design, option)
             for design in args.design or sorted(os.listdir(args.path))
             for option in sorted(os.listdir(os.path.join(args.path, design)))
             if os.path.isdir(os.path.join(args.path, design, option))]

    with Pool(processes=args.num_workers) as pool:
        pool.map(save_graph, tasks)
