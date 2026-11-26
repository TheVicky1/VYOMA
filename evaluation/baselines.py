"""Reproducible Persistence and 366-slot Train-Only Seasonal Climatology baselines."""

from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd


def persistence_rollout(history_physical: np.ndarray, steps: int) -> np.ndarray:
    """Repeat the final observed physical state `history_physical[-1]` for `steps` days."""
    if history_physical.ndim != 4 or history_physical.shape[0] < 1:
        raise ValueError(f"Expected [T_in, 6, 32, 36] history, got {history_physical.shape}")
    if steps < 1:
        raise ValueError(f"steps must be >= 1, got {steps}")
    last = np.asarray(history_physical[-1], dtype=np.float32)
    return np.repeat(last[None, ...], steps, axis=0).astype(np.float32, copy=True)


def doy_slot_366(d: dt.date | pd.Timestamp) -> int:
    """Map calendar month/day to 0..365 using leap reference year 2000 (matching monsoon_r1/stats.py).

    Note: This 366-slot calendar-day indexing is distinct from the model's fixed
    365-day `doy_sincos` phase encoding.
    """
    ref = dt.date(2000, int(d.month), int(d.day))
    return (ref - dt.date(2000, 1, 1)).days


class SeasonalClimatology:
    """366-slot circular-smoothed seasonal climatology fitted strictly on training dates."""

    def __init__(self, table_366: np.ndarray, train_day_count: int, smooth_days: int = 15) -> None:
        self.table_366 = np.asarray(table_366, dtype=np.float32)
        self.train_day_count = int(train_day_count)
        self.smooth_days = int(smooth_days)

    @classmethod
    def fit(
        cls,
        data_phys: np.ndarray,
        dates: pd.DatetimeIndex,
        train_indices: np.ndarray,
        smooth_days: int = 15,
    ) -> SeasonalClimatology:
        """Fit 366-slot climatology exclusively from `train_indices` (2005-2017)."""
        if len(train_indices) == 0:
            raise ValueError("train_indices must not be empty")
        if smooth_days < 1 or smooth_days % 2 == 0:
            raise ValueError(f"smooth_days must be a positive odd integer, got {smooth_days}")

        clim = np.zeros((366,) + data_phys.shape[1:], dtype=np.float64)
        cnt = np.zeros(366, dtype=np.float64)
        for idx in train_indices:
            slot = doy_slot_366(dates[int(idx)])
            clim[slot] += data_phys[int(idx)]
            cnt[slot] += 1.0
        clim /= np.maximum(cnt, 1.0)[:, None, None, None]

        half = smooth_days // 2
        smoothed = np.zeros_like(clim)
        for k in range(366):
            smoothed[k] = np.mean([clim[(k + offset) % 366] for offset in range(-half, half + 1)], axis=0)
        return cls(smoothed.astype(np.float32), train_day_count=len(train_indices), smooth_days=smooth_days)

    def forecast_for_dates(self, target_dates: pd.DatetimeIndex | list[pd.Timestamp | dt.date]) -> np.ndarray:
        """Return [len(target_dates), 6, 32, 36] float32 climatology forecast."""
        slots = [doy_slot_366(d) for d in target_dates]
        return self.table_366[slots].astype(np.float32, copy=True)

