"""ParaFormer and the HGNN and GNN baselines of the paper."""
import torch
import torch.nn as nn
import torch.nn.functional as F
import dgl
from dgl.nn.pytorch import SAGEConv, HeteroGraphConv

from nodeformer import NodeFormerConv

# net -> pin, pin -> net, and pin <-> pin (input and output pins of the same cell)
EDGE_TYPES = ('nwp', 'pwn', 'pcp')

# graphs per batch in the experiments of the paper
PAPER_BATCH = {'paraformer': 2, 'hgnn': 4, 'gnn': 4}


def hetero_conv(hidden_feat):
    """One kernel per edge type. A pin averages what it receives over 'nwp' and 'pcp'."""
    return HeteroGraphConv({etype: SAGEConv(hidden_feat, hidden_feat, 'mean') for etype in EDGE_TYPES},
                           aggregate='mean')


def net_graph(graph):
    """The net-only graph of the GNN baseline: every pin-to-pin edge u -> v of a cell becomes an edge from
    the net of pin u to the net of pin v."""
    pin, net = graph.edges(etype='pwn')
    net_of_pin = torch.full((graph.num_nodes('pin'),), -1, dtype=torch.long, device=graph.device)
    net_of_pin[pin] = net
    u, v = graph.edges(etype='pcp')
    src, dst = net_of_pin[u], net_of_pin[v]
    keep = (src >= 0) & (dst >= 0)
    return dgl.graph((src[keep], dst[keep]), num_nodes=graph.num_nodes('net'))


class RCModel(nn.Module):
    """FC head of each task: net embedding -> wire R, wire C. Softplus keeps both non-negative."""
    def add_heads(self, hidden_feat):
        self.res_lin1 = nn.Linear(hidden_feat, hidden_feat)
        self.res_lin2 = nn.Linear(hidden_feat, 1)
        self.cap_lin1 = nn.Linear(hidden_feat, hidden_feat)
        self.cap_lin2 = nn.Linear(hidden_feat, 1)

    def heads(self, net):
        res = F.softplus(self.res_lin2(F.elu(self.res_lin1(net)))).squeeze(-1)
        cap = F.softplus(self.cap_lin2(F.elu(self.cap_lin1(net)))).squeeze(-1)
        return res, cap


class ParaFormer(RCModel):
    """Heterogeneous GNN on the pin/net graph (topological) + kernelized all-pair attention between
    the net nodes (geometric), followed by one FC head per task."""
    def __init__(self, in_net_feat=9, in_pin_feat=6, hidden_feat=16, num_heads=4, nb_features=30):
        super().__init__()
        self.pin_lin = nn.Linear(in_pin_feat, hidden_feat)
        self.net_lin = nn.Linear(in_net_feat, hidden_feat)
        self.conv1 = hetero_conv(hidden_feat)
        self.conv2 = hetero_conv(hidden_feat)
        self.tran1 = NodeFormerConv(hidden_feat, hidden_feat, num_heads, nb_features)
        self.tran2 = NodeFormerConv(hidden_feat, hidden_feat, num_heads, nb_features)
        self.ln1 = nn.LayerNorm(hidden_feat)
        self.ln2 = nn.LayerNorm(hidden_feat)
        self.add_heads(hidden_feat)

    def forward(self, graph):
        feat = {'pin': F.elu(self.pin_lin(graph.ndata['feat']['pin'])),
                'net': F.elu(self.net_lin(graph.ndata['feat']['net']))}
        for conv, tran, ln in ((self.conv1, self.tran1, self.ln1), (self.conv2, self.tran2, self.ln2)):
            attn = ln(tran(feat['net']) + feat['net'])
            feat = conv(graph, feat)
            feat = {'pin': F.elu(feat['pin']), 'net': F.elu((feat['net'] + attn) / 2)}
        return self.heads(feat['net'])


class HGNN(RCModel):
    """HGNN baseline: ParaFormer without the graph transformer."""
    def __init__(self, in_net_feat=9, in_pin_feat=6, hidden_feat=16):
        super().__init__()
        self.pin_lin = nn.Linear(in_pin_feat, hidden_feat)
        self.net_lin = nn.Linear(in_net_feat, hidden_feat)
        self.conv1 = hetero_conv(hidden_feat)
        self.conv2 = hetero_conv(hidden_feat)
        self.add_heads(hidden_feat)

    def forward(self, graph):
        feat = {'pin': F.elu(self.pin_lin(graph.ndata['feat']['pin'])),
                'net': F.elu(self.net_lin(graph.ndata['feat']['net']))}
        for conv in (self.conv1, self.conv2):
            feat = {ntype: F.elu(h) for ntype, h in conv(graph, feat).items()}
        return self.heads(feat['net'])


class GNN(RCModel):
    """GNN baseline: GraphSAGE on the net-only graph (homogeneous), with the net features only."""
    def __init__(self, in_net_feat=9, hidden_feat=16):
        super().__init__()
        self.net_lin = nn.Linear(in_net_feat, hidden_feat)
        self.conv1 = SAGEConv(hidden_feat, hidden_feat, 'mean')
        self.conv2 = SAGEConv(hidden_feat, hidden_feat, 'mean')
        self.add_heads(hidden_feat)

    def forward(self, graph):
        homo = net_graph(graph)
        net = F.elu(self.net_lin(graph.ndata['feat']['net']))
        for conv in (self.conv1, self.conv2):
            net = F.elu(conv(homo, net))
        return self.heads(net)


MODELS = {'paraformer': ParaFormer, 'hgnn': HGNN, 'gnn': GNN}


def build_model(args):
    if args.model == 'gnn':
        return GNN(args.in_net_feat, args.hidden_feat).to(args.device)
    return MODELS[args.model](args.in_net_feat, args.in_pin_feat, args.hidden_feat).to(args.device)
