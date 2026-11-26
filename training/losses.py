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
    w_tp_var: float = 0.0,
    lat_weights: torch.Tensor | None = None,
    channel_weights: torch.Tensor | None = None,
) -> torch.Tensor:
    """Combined normalized MSE + log-rain L1 + spatial gradient L1 + optional tp variance match."""
    sq_err = (pred_norm - target_norm) ** 2
    if channel_weights is not None:
        sq_err = sq_err * channel_weights.view(1, -1, 1, 1)
    if lat_weights is not None:
        sq_err = sq_err * lat_weights.view(1, 1, -1, 1)
    mse = sq_err.mean()
    tp_l1 = F.l1_loss(pred_norm[:, TP_INDEX], target_norm[:, TP_INDEX])
    grad = spatial_gradient_l1(pred_norm, target_norm)
    loss = w_state_mse * mse + w_tp_l1 * tp_l1 + w_grad_l1 * grad
    if w_tp_var > 0.0:
        pred_var = pred_norm[:, TP_INDEX].var(dim=(-2, -1), unbiased=False)
        targ_var = target_norm[:, TP_INDEX].var(dim=(-2, -1), unbiased=False)
        loss = loss + w_tp_var * F.l1_loss(pred_var, targ_var)
    return loss

