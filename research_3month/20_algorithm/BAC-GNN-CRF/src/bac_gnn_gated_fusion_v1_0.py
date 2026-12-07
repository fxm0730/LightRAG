
"""Adaptive scalar gated fusion for BAC-GNN-CRF."""

import torch
from torch import nn


class AdaptiveGatedFusion(nn.Module):

    def __init__(self, original_fusion):

        super().__init__()

        self.bac_dim = original_fusion.bac_dim
        self.graph_dim = original_fusion.graph_dim

        self.W1 = original_fusion.W1
        self.W2 = original_fusion.W2

        if self.W1.weight.device.type != "cpu":
            raise ValueError("Attach gate on CPU first")

        with torch.random.fork_rng(devices=[]):

            self.gate = nn.Linear(
                self.bac_dim + self.graph_dim,
                1,
                bias=True
            )

            nn.init.zeros_(self.gate.weight)
            nn.init.zeros_(self.gate.bias)

    def gate_values(self, H, Q):

        return 2.0 * torch.sigmoid(
            self.gate(torch.cat((H, Q), dim=-1))
        )

    def forward(self, H, Q, token_mask):

        if H.ndim != 3 or Q.ndim != 3:
            raise ValueError("Invalid feature rank")

        if H.shape[:2] != Q.shape[:2]:
            raise ValueError("H/Q alignment mismatch")

        if H.shape[-1] != self.bac_dim:
            raise ValueError("Invalid BAC dimension")

        if Q.shape[-1] != self.graph_dim:
            raise ValueError("Invalid graph dimension")

        if token_mask.shape != H.shape[:2]:
            raise ValueError("Invalid token mask")

        if token_mask.dtype != torch.bool:
            raise ValueError("Expected boolean mask")

        g = self.gate_values(H, Q)

        R = self.W1(H) + g * self.W2(Q)

        return R.masked_fill(
            ~token_mask.unsqueeze(-1),
            0.0
        )


def attach_adaptive_gate(model):

    model.fusion = AdaptiveGatedFusion(
        model.fusion
    )

    return model
