"""Kernelized all-pair attention with linear complexity.

Adapted from NodeFormer (Wu et al., NeurIPS 2022, https://github.com/qitianwu/NodeFormer),
which approximates the softmax attention kernel with positive random features (Performer).
"""
import torch
import torch.nn as nn


def get_softmax_kernel(data, projection_matrix, is_query, eps=1e-6):
    data = data * data.shape[-1] ** -0.25
    ratio = projection_matrix.shape[0] ** -0.5

    data_dash = torch.einsum("bhnd,md->bhnm", data, projection_matrix)
    diag_data = torch.square(data).sum(dim=-1, keepdim=True) / 2.0

    max_dash = data_dash.max(dim=-1, keepdim=True)[0]
    if not is_query:
        max_dash = max_dash.max(dim=-2, keepdim=True)[0]

    return ratio * (torch.exp(data_dash - diag_data - max_dash) + eps)


def get_projection_matrix(m, d):
    """m x d random feature matrix made of orthogonal blocks. Seeds are fixed so that the
    same matrix is rebuilt when a trained model is loaded."""
    def randn(shape, seed):
        return torch.randn(shape, generator=torch.Generator().manual_seed(seed))

    blocks = []
    for seed in range(-(-m // d)):
        q, _ = torch.linalg.qr(randn((d, d), seed), mode='reduced')
        blocks.append(q.t())
    final_matrix = torch.vstack(blocks)[:m]

    multiplier = torch.norm(randn((m, d), m // d + 1), dim=1)
    return torch.diag(multiplier) @ final_matrix


class NodeFormerConv(nn.Module):
    def __init__(self, in_feats, out_feats, num_heads, nb_features):
        super().__init__()
        self.Wq = nn.Linear(in_feats, num_heads * out_feats)
        self.Wk = nn.Linear(in_feats, num_heads * out_feats)
        self.Wv = nn.Linear(in_feats, num_heads * out_feats)
        self.Wo = nn.Linear(num_heads * out_feats, out_feats)

        self.out_feats = out_feats
        self.num_heads = num_heads
        # Not a learnable weight, so it is kept out of the checkpoints.
        self.register_buffer('projection_matrix', get_projection_matrix(nb_features, out_feats), persistent=False)

    def forward(self, z):   # z: [N, D_in] -> [N, D_out]
        z = z.unsqueeze(0)
        b, n, _ = z.shape

        q = self.Wq(z).reshape(b, n, self.num_heads, self.out_feats)    # [B, N, H, D]
        k = self.Wk(z).reshape(b, n, self.num_heads, self.out_feats)
        v = self.Wv(z).reshape(b, n, self.num_heads, self.out_feats)

        q = get_softmax_kernel(q, self.projection_matrix, True)         # [B, N, H, M]
        k = get_softmax_kernel(k, self.projection_matrix, False)

        # Eq. (4): the sums over all nodes are computed once and shared by every query node.
        kv_sum = torch.einsum("bnhm,bnhd->bhmd", k, v)
        num = torch.einsum("bnhm,bhmd->bnhd", q, kv_sum)

        k_sum = torch.einsum("bnhm->bhm", k)
        den = torch.einsum("bnhm,bhm->bnh", q, k_sum).unsqueeze(-1)

        return self.Wo((num / den).flatten(-2, -1)).squeeze(0)
