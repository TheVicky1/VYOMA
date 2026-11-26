"""Compact Residual CNN for autoregressive daily Monsoon Twin transitions."""

from __future__ import annotations

import torch
from torch import nn


class ChannelLayerNorm(nn.Module):
    """Per-pixel channel normalization with zero instantaneous spatial coupling."""

    def __init__(self, channels: int, eps: float = 1e-5) -> None:
        super().__init__()
        self.norm = nn.LayerNorm(channels, eps=eps)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.norm(x.permute(0, 2, 3, 1)).permute(0, 3, 1, 2)


class ResidualBlock(nn.Module):
    """Two-layer 3x3 residual block with local ChannelLayerNorm and replicate padding."""

    def __init__(self, channels: int) -> None:
        super().__init__()
        self.conv1 = nn.Conv2d(channels, channels, kernel_size=3, padding=1, padding_mode="replicate")
        self.norm1 = ChannelLayerNorm(channels)
        self.act = nn.GELU()
        self.conv2 = nn.Conv2d(channels, channels, kernel_size=3, padding=1, padding_mode="replicate")
        self.norm2 = ChannelLayerNorm(channels)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        residual = x
        out = self.act(self.norm1(self.conv1(x)))
        out = self.norm2(self.conv2(out))
        return self.act(out + residual)


class MonsoonResCNN(nn.Module):
    """Compact residual CNN predicting normalized next-day state from 3-day history + static + phase."""

    def __init__(
        self,
        history_days: int = 3,
        dynamic_channels: int = 6,
        static_channels: int = 2,
        hidden_channels: int = 48,
        num_blocks: int = 4,
    ) -> None:
        super().__init__()
        self.history_days = history_days
        self.dynamic_channels = dynamic_channels
        self.static_channels = static_channels
        in_channels = history_days * dynamic_channels + static_channels + 2  # +2 for sin/cos phase

        self.stem = nn.Sequential(
            nn.Conv2d(in_channels, hidden_channels, kernel_size=3, padding=1, padding_mode="replicate"),
            ChannelLayerNorm(hidden_channels),
            nn.GELU(),
        )
        self.blocks = nn.Sequential(*(ResidualBlock(hidden_channels) for _ in range(num_blocks)))
        self.head = nn.Conv2d(hidden_channels, dynamic_channels, kernel_size=3, padding=1, padding_mode="replicate")

    def forward(
        self,
        history_norm: torch.Tensor,
        static_norm: torch.Tensor,
        phase_sincos: torch.Tensor,
    ) -> torch.Tensor:
        """Predict next normalized state [B, 6, H, W].

        Args:
            history_norm: [B, 3, 6, H, W] normalized history (oldest first).
            static_norm: [B, 2, H, W] or [2, H, W] normalized static fields.
            phase_sincos: [B, 2] source-day seasonal [sin, cos].
        """
        bsz, t_steps, ch, h, w = history_norm.shape
        hist_flat = history_norm.reshape(bsz, t_steps * ch, h, w)
        if static_norm.ndim == 3:
            static_b = static_norm.unsqueeze(0).expand(bsz, -1, -1, -1)
        else:
            static_b = static_norm
        phase_grid = phase_sincos.view(bsz, 2, 1, 1).expand(bsz, 2, h, w)

        x = torch.cat([hist_flat, static_b, phase_grid], dim=1)
        feat = self.blocks(self.stem(x))
        delta_norm = self.head(feat)
        # Residual update from the last observed normalized state
        return history_norm[:, -1] + delta_norm
