"""Loss functions for joint state, rainfall, and spatial structure preservation."""

from __future__ import annotations

import torch
import torch.nn.functional as F

from inference.transforms import TP_INDEX


def spatial_gradient_l1(pred: torch.Tensor, target: torch.Tensor) -> torch.Tensor:
    """L1 difference of horizontal and vertical spatial gradients to discourage over-smoothing."""
    pred_dx = pred[..., :, 1:] - pred[..., :, :-1]
    targ_dx = target[..., :, 1:] - target[..., :, :-1]
    pred_dy = pred[..., 1:, :] - pred[..., :-1, :]
    targ_dy = target[..., 1:, :] - target[..., :-1, :]
    return 0.5 * (F.l1_loss(pred_dx, targ_dx) + F.l1_loss(pred_dy, targ_dy))


def compute_step_loss(
    pred_norm: torch.Tensor,
    target_norm: torch.Tensor,
    w_state_mse: float = 1.0,
    w_tp_l1: float = 0.15,
    w_grad_l1: float = 0.10,
) -> torch.Tensor:
    """Combined normalized MSE + log-rain L1 + spatial gradient L1."""
    mse = F.mse_loss(pred_norm, target_norm)
    tp_l1 = F.l1_loss(pred_norm[:, TP_INDEX], target_norm[:, TP_INDEX])
    grad = spatial_gradient_l1(pred_norm, target_norm)
    return w_state_mse * mse + w_tp_l1 * tp_l1 + w_grad_l1 * grad

