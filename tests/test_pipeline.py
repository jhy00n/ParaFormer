"""Smoke test of the whole flow on tiny random designs (no EDA tool needed): python tests/test_pipeline.py

The random designs are written in the file format of extract/main.py, and the timing and power
analysis outputs of sta/main.py are faked, so only the Python side of the flow is exercised.
"""
import os
import subprocess
import sys
import tempfile
import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, 'predict'))
OPTION = 'track_6T_clk_1000_ar_1_util_0.70_rmax_8'
NET_HEADER = ('lx,ly,ux,uy,area,pin_lx,pin_ly,num_fanout,pin_max_cap_rise,pin_max_cap_fall,pin_min_cap_rise,'
              'pin_min_cap_fall,wire_max_cap_rise,wire_max_cap_fall,wire_min_cap_rise,wire_min_cap_fall,'
              'wire_max_resistance,wire_min_resistance,wire_length').split(',')
PIN_HEADER = 'direction,x,y,max_cap_rise,max_cap_fall,min_cap_rise,min_cap_fall'.split(',')


def write_random_design(path, rng, num_cells=40):
    """Cell i drives net n<i> and reads two earlier nets; net 'in' comes from a port and has no features."""
    os.makedirs(path)
    connection, pins = [], []
    for i in range(num_cells):
        connection.append((f'top/U{i}/Y', 'out', f'n{i}'))
        for j in range(2):
            pins.append(f'top/U{i}/A{j}')
            connection.append((pins[-1], 'in', f'n{rng.integers(i)}' if i else 'in'))
    pd.DataFrame(connection, columns=['pin', 'direction', 'net']).to_csv(f'{path}/connection.csv', index=False)

    nets = pd.Index([f'n{i}' for i in range(num_cells)], name='name')
    feature = pd.DataFrame(rng.random((num_cells, len(NET_HEADER))) + 0.1, index=nets, columns=NET_HEADER)
    feature.loc['n0', 'pin_lx'] = np.nan                                  # n0 has no driver pin location
    feature.to_csv(f'{path}/net_feature.csv')
    (feature * 1.5).drop('n1').to_csv(f'{path}/net_label.csv')            # n1 has no label -> not in the graph
    pd.DataFrame(rng.random((len(pins), len(PIN_HEADER))), index=pd.Index(pins, name='name'),
                 columns=PIN_HEADER).to_csv(f'{path}/pin_feature.csv')

    arcs = pd.DataFrame(rng.random((50, 6)), columns='fromMaxRise,fromMaxFall,fromMaxTran,toMaxRise,toMaxFall,toMaxTran'.split(','))
    for step, scale in (('route', 1.0), ('paraformer_grad', 1.0), ('worse', 1.1)):
        (arcs * scale).to_csv(f'{path}/{step}_wire_delay.csv', index=False)
        (arcs * scale).to_csv(f'{path}/{step}_cell_delay.csv', index=False)
        pd.DataFrame({'total_power': [2.0 * scale]}).to_csv(f'{path}/{step}_power.csv', index=False)


def run(script, *args, cwd):
    result = subprocess.run([sys.executable, os.path.join(REPO, script), *args], cwd=cwd, check=True,
                            stdout=subprocess.PIPE, universal_newlines=True)
    return result.stdout


def check_spef(data_dir, pred_csv):
    """The RC of a net is divided over its segments by their distance to the center of the bounding box."""
    pred = pd.read_csv(pred_csv, index_col='name')
    net_feature = pd.read_csv(os.path.join(data_dir, 'net_feature.csv'), index_col='name')
    pin_feature = pd.read_csv(os.path.join(data_dir, 'pin_feature.csv'), index_col='name')
    connection = pd.read_csv(os.path.join(data_dir, 'connection.csv'))
    d_nets = open(os.path.join(data_dir, 'paraformer_grad.spef')).read().split('*D_NET ')[1:]
    assert len(d_nets) == len(set(connection[connection['direction'] == 'in']['net']) & set(pred.index))

    for d_net in d_nets:
        net = d_net.split()[0]
        caps = [float(line.split()[2]) for line in d_net.split('*CAP\n')[1].split('\n\n')[0].split('\n')]
        assert abs(sum(caps) - pred.loc[net, 'cap'] * 1e-3) < 1e-9             # SPEF in pF, prediction in fF
        segments = [line.split() for line in d_net.split('*RES\n')[1].split('*END')[0].strip().split('\n')]
        res = np.array([float(segment[3]) for segment in segments])
        assert abs(res.sum() - pred.loc[net, 'res']) < 1e-4

        f = net_feature.loc[net]
        x, y = (f['lx'] + f['ux']) / 2, (f['ly'] + f['uy']) / 2
        sinks = pin_feature.loc[['/'.join(segment[2].rsplit(':', 1)) for segment in segments[1:]]]
        dist = np.array([abs(f['pin_lx'] - x) + abs(f['pin_ly'] - y), *(abs(sinks['x'] - x) + abs(sinks['y'] - y))])
        if net == 'n0':
            dist = np.ones(len(dist))                                           # even split without a pin location
        assert np.allclose(res / res.sum(), dist / dist.sum()), net
        assert np.allclose(caps, np.insert(sum(caps) * dist / dist.sum() / 2, 1, sum(caps) / 2)), net


def check_grad_norm():
    """The loss of a task is scaled by (mean gradient norm / its gradient norm) ** 1.5."""
    import torch
    from main import grad_norm

    torch.manual_seed(0)
    model, x = torch.nn.Linear(3, 2), torch.randn(16, 3)
    out = model(x)
    losses = [100 * out[:, 0].pow(2).mean(), out[:, 1].pow(2).mean()]
    norms = torch.stack([torch.cat([g.flatten() for g in torch.autograd.grad(loss, model.parameters(), retain_graph=True)]).norm()
                         for loss in losses])
    scale = (norms.mean() / norms) ** 1.5
    assert scale[0] < 1 < scale[1]                                         # the larger gradient is slowed down
    assert torch.isclose(grad_norm(model, losses), (scale * torch.stack(losses)).sum(), rtol=1e-4)


if __name__ == '__main__':
    import dgl
    from main import TRAIN_DESIGNS, TEST_DESIGNS
    from model import EDGE_TYPES

    check_grad_norm()

    with tempfile.TemporaryDirectory() as tmp:
        rng = np.random.default_rng(0)
        for design in TRAIN_DESIGNS + TEST_DESIGNS:
            write_random_design(os.path.join(tmp, 'extracted', design, OPTION), rng)

        run('predict/load_data.py', '-p', 'extracted', '--num_workers', '2', cwd=tmp)
        (graph,), label = dgl.load_graphs(os.path.join(tmp, 'dataset', 'spi_top', OPTION, 'graph.bin'))
        assert sorted(graph.etypes) == sorted(EDGE_TYPES)
        assert graph.num_nodes('net') == 39 and graph.num_nodes('pin') == 80 + 39     # sink pins + driver pins
        assert graph.ndata['feat']['net'].shape == (39, 9) and graph.ndata['feat']['pin'].shape[1] == 6
        assert label['net'].shape == (39, 2)

        for options in ([], ['--gradnorm']):
            run('predict/main.py', '-e', '10', '--num_workers', '0', *options, cwd=tmp)
        run('predict/test.py', '-c', 'checkpoint/paraformer/run_0/10_epochs.pth', '-s', 'result/paraformer', cwd=tmp)
        run('predict/test.py', '-c', 'checkpoint/paraformer_grad/run_0/10_epochs.pth', '-s', 'result/paraformer_grad', cwd=tmp)

        run('spef/get_spef_predict.py', '--data_dir', 'extracted', '--pred_dir', 'result/paraformer_grad', cwd=tmp)
        check_spef(os.path.join(tmp, 'extracted', 'keccak', OPTION),
                   os.path.join(tmp, 'result', 'paraformer_grad', 'keccak', OPTION + '.csv'))

        out = run('compare/compare_results.py', '--data_dir', 'extracted', '--prediction', 'paraformer_grad', cwd=tmp)
        assert out.splitlines()[1].split('\t')[1:] == ['1.0000', '1.0000', '0.00'], out
        out = run('compare/compare_results.py', '--data_dir', 'extracted', '--prediction', 'worse', cwd=tmp)
        wire_r2, cell_r2, power = map(float, out.splitlines()[1].split('\t')[1:])
        assert wire_r2 < 1 and wire_r2 == cell_r2 and abs(power - 10) < 0.01, out

    print('OK')
