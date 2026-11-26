"""PyTorch dataset for chronological Monsoon Twin rollout windows."""

from __future__ import annotations

import math
import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset

from inference.transforms import TransformParams, normalize_dynamic_np


def _doy_sincos_array(dates: pd.DatetimeIndex) -> np.ndarray:
    """Compute [N, 2] seasonal [sin, cos] using fixed 365-day denominator."""
    doys = dates.dayofyear.to_numpy(dtype=np.float64)
    angles = 2.0 * math.pi * doys / 365.0
    return np.stack([np.sin(angles), np.cos(angles)], axis=1).astype(np.float32)


class MonsoonWindowDataset(Dataset):
    """Pre-normalized chronological rollout window dataset."""

    def __init__(
        self,
        data_phys: np.ndarray,
        dates: pd.DatetimeIndex,
        windows: list[tuple[int, int]],
        params: TransformParams,
        history_days: int = 3,
    ) -> None:
        self.data_norm = normalize_dynamic_np(data_phys, params)
        self.phases = _doy_sincos_array(dates)
        self.windows = windows
        self.history_days = history_days

    def __len__(self) -> int:
        return len(self.windows)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        start_idx, end_idx = self.windows[idx]
        hist_end = start_idx + self.history_days
        hist = self.data_norm[start_idx:hist_end]  # [3, 6, 32, 36]
        targets = self.data_norm[hist_end : end_idx + 1]  # [H, 6, 32, 36]
        # Source-day phase for each step: [hist_end-1 .. end_idx-1]
        step_phases = self.phases[hist_end - 1 : end_idx]  # [H, 2]
        return (
            torch.from_numpy(hist),
            torch.from_numpy(targets),
            torch.from_numpy(step_phases),
        )

