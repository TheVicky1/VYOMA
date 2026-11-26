"""Autoregressive sliding-window rollout for deterministic CPU inference."""

from __future__ import annotations

import numpy as np
import torch

from inference.transforms import (
    TransformParams,
    advance_phase,
    denormalize_dynamic_np,
    normalize_dynamic_np,
    normalize_static_np,
)
from inference.validation import validate_physical_output


def run_autoregressive_rollout(
    model: torch.nn.Module,
    history_physical: np.ndarray,
    static_physical: np.ndarray,
    phase_init: np.ndarray,
    steps: int,
    params: TransformParams,
    device: str = "cpu",
) -> np.ndarray:
    """Run `steps` autoregressive daily transitions and return physical [steps, 6, 32, 36]."""
    hist_norm = normalize_dynamic_np(history_physical, params)  # [3, 6, 32, 36]
    static_norm = normalize_static_np(static_physical, params)  # [2, 32, 36]

    hist_tensor = torch.from_numpy(hist_norm).unsqueeze(0).to(device)  # [1, 3, 6, 32, 36]
    static_tensor = torch.from_numpy(static_norm).to(device)  # [2, 32, 36]

    cur_phase = (float(phase_init[0]), float(phase_init[1]))
    preds_norm: list[np.ndarray] = []

    with torch.inference_mode():
        for _ in range(steps):
            phase_tensor = torch.tensor(cur_phase, dtype=torch.float32, device=device).unsqueeze(0)
            next_norm = model(hist_tensor, static_tensor, phase_tensor)  # [1, 6, 32, 36]
            preds_norm.append(next_norm.squeeze(0).cpu().numpy())

            # Slide 3-day window and advance source-day seasonal phase
            hist_tensor = torch.cat([hist_tensor[:, 1:], next_norm.unsqueeze(1)], dim=1)
            cur_phase = advance_phase(cur_phase, steps=1)

    rollout_norm = np.stack(preds_norm, axis=0).astype(np.float32)  # [steps, 6, 32, 36]
    rollout_phys = denormalize_dynamic_np(rollout_norm, params)
    return validate_physical_output(rollout_phys)

