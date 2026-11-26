"""Experimental C6-A multi-scale residual CNN transition model.

Isolated from ``models/transition.py`` (``MonsoonResCNN``) so baseline C3-A/C5-A
behavior, checkpoints, and production inference defaults remain untouched.
"""

from __future__ import annotations

import torch
from torch import nn

from models.transition import ChannelLayerNorm


class MultiScaleResidualBlock(nn.Module):
    """Residual block with parallel local (d=1) and large-scale (d=3) 3x3 branches."""

    def __init__(
        self,
        channels: int,
        local_dilation: int = 1,
        large_dilation: int = 3,
    ) -> None:
        super().__init__()
        if channels % 2 != 0 or channels <= 0:
            raise ValueError(f"channels must be a positive even integer, got {channels}")
        if local_dilation < 1 or large_dilation < 1:
            raise ValueError("dilations must be >= 1")

        branch_channels = channels // 2
        self.branch_local = nn.Conv2d(
            channels,
            branch_channels,
            kernel_size=3,
            padding=local_dilation,
            dilation=local_dilation,
            padding_mode="replicate",
        )
        self.branch_large = nn.Conv2d(
            channels,
            branch_channels,
            kernel_size=3,
            padding=large_dilation,
            dilation=large_dilation,
            padding_mode="replicate",
        )
        self.norm1 = ChannelLayerNorm(channels)
        self.act = nn.GELU()
        self.conv2 = nn.Conv2d(
            channels,
            channels,
            kernel_size=3,
            padding=1,
            padding_mode="replicate",
        )
        self.norm2 = ChannelLayerNorm(channels)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        local_out = self.branch_local(x)
        large_out = self.branch_large(x)
        h = torch.cat([local_out, large_out], dim=1)
        h = self.act(self.norm1(h))
        h = self.norm2(self.conv2(h))
        return self.act(x + h)


class MultiScaleBranchResCNN(nn.Module):
    """C6-A multi-scale transition model matching MonsoonResCNN's I/O contract."""

    def __init__(
        self,
        history_days: int = 3,
        dynamic_channels: int = 6,
        static_channels: int = 2,
        hidden_channels: int = 48,
        num_blocks: int = 4,
        local_dilation: int = 1,
        large_dilation: int = 3,
    ) -> None:
        super().__init__()
        self.history_days = history_days
        self.dynamic_channels = dynamic_channels
        self.static_channels = static_channels
        self.hidden_channels = hidden_channels
        self.num_blocks = num_blocks
        self.local_dilation = local_dilation
        self.large_dilation = large_dilation

        in_channels = history_days * dynamic_channels + static_channels + 2
        self.stem = nn.Sequential(
            nn.Conv2d(
                in_channels,
                hidden_channels,
                kernel_size=3,
                padding=1,
                padding_mode="replicate",
            ),
            ChannelLayerNorm(hidden_channels),
            nn.GELU(),
        )
        self.blocks = nn.ModuleList(
            [
                MultiScaleResidualBlock(
                    hidden_channels,
                    local_dilation=local_dilation,
                    large_dilation=large_dilation,
                )
                for _ in range(num_blocks)
            ]
        )
        self.head = nn.Conv2d(
            hidden_channels,
            dynamic_channels,
            kernel_size=3,
            padding=1,
            padding_mode="replicate",
        )

    def forward(
        self,
        history_norm: torch.Tensor,
        static_norm: torch.Tensor,
        phase_sincos: torch.Tensor,
    ) -> torch.Tensor:
        if history_norm.ndim != 5:
            raise ValueError(
                f"history_norm must be 5D [B, T, C, H, W], got shape {tuple(history_norm.shape)}"
            )
        if phase_sincos.ndim != 2 or phase_sincos.shape[1] != 2:
            raise ValueError(
                f"phase_sincos must be 2D [B, 2], got shape {tuple(phase_sincos.shape)}"
            )

        b, t, c, h, w = history_norm.shape
        if t != self.history_days or c != self.dynamic_channels:
            raise ValueError(
                f"history_norm expected [B, {self.history_days}, {self.dynamic_channels}, H, W], "
                f"got {tuple(history_norm.shape)}"
            )
        if static_norm.ndim == 3:
            if static_norm.shape != (self.static_channels, h, w):
                raise ValueError(
                    f"static_norm expected {(self.static_channels, h, w)}, "
                    f"got {tuple(static_norm.shape)}"
                )
            static_b = static_norm.unsqueeze(0).expand(b, -1, -1, -1)
        elif static_norm.ndim == 4:
            if static_norm.shape != (b, self.static_channels, h, w):
                raise ValueError(
                    f"static_norm expected {(b, self.static_channels, h, w)}, "
                    f"got {tuple(static_norm.shape)}"
                )
            static_b = static_norm
        else:
            raise ValueError(
                f"static_norm must be 3D [S, H, W] or 4D [B, S, H, W], "
                f"got shape {tuple(static_norm.shape)}"
            )
        if phase_sincos.shape[0] != b:
            raise ValueError(
                f"phase_sincos batch size {phase_sincos.shape[0]} != {b}"
            )

        hist_flat = history_norm.reshape(b, t * c, h, w)
        phase_map = phase_sincos[:, :, None, None].expand(b, 2, h, w)
        x = torch.cat([hist_flat, static_b, phase_map], dim=1)
        feat = self.stem(x)
        for block in self.blocks:
            feat = block(feat)
        delta_norm = self.head(feat)
        return history_norm[:, -1] + delta_norm

