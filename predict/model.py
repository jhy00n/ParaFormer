import torch.nn as nn
import torch.nn.functional as F
from dgl.nn.pytorch import SAGEConv, HeteroGraphConv

from nodeformer import NodeFormerConv

# net -> pin, pin -> net, and pin <-> pin (input and output pins of the same cell)
EDGE_TYPES = ('nwp', 'pwn', 'pcp')


def hetero_conv(hidden_feat):
    # One kernel per edge type. A pin averages what it receives over 'nwp' and 'pcp'.
    return HeteroGraphConv({etype: SAGEConv(hidden_feat, hidden_feat, 'mean') for etype in EDGE_TYPES},
                           aggregate='mean')


class ParaFormer(nn.Module):
    """Heterogeneous GNN on the pin/net graph (topological) + kernelized all-pair attention between
    the net nodes (geometric), followed by one FC head per task: net embedding -> wire R, wire C."""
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
        self.res_lin1 = nn.Linear(hidden_feat, hidden_feat)
        self.res_lin2 = nn.Linear(hidden_feat, 1)
        self.cap_lin1 = nn.Linear(hidden_feat, hidden_feat)
        self.cap_lin2 = nn.Linear(hidden_feat, 1)

    def forward(self, graph):
        feat = {'pin': F.elu(self.pin_lin(graph.ndata['feat']['pin'])),
                'net': F.elu(self.net_lin(graph.ndata['feat']['net']))}
        for conv, tran, ln in ((self.conv1, self.tran1, self.ln1), (self.conv2, self.tran2, self.ln2)):
            # The attention spans every net of the input graph (of the whole batch during training).
            attn = ln(tran(feat['net']) + feat['net'])
            feat = conv(graph, feat)
            feat = {'pin': F.elu(feat['pin']), 'net': F.elu((feat['net'] + attn) / 2)}

        # Softplus keeps both predictions non-negative.
        res = F.softplus(self.res_lin2(F.elu(self.res_lin1(feat['net'])))).squeeze(-1)
        cap = F.softplus(self.cap_lin2(F.elu(self.cap_lin1(feat['net'])))).squeeze(-1)
        return res, cap
