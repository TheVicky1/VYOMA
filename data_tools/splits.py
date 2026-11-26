"""Chronological dataset partitioning, consecutive windowing, and leakage assertions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class SplitSpec:
    """Inclusive date bounds for a chronological partition."""

    name: str
    start: pd.Timestamp
    end: pd.Timestamp


def parse_split_specs(splits_cfg: dict[str, Any]) -> dict[str, SplitSpec]:
    """Parse train/val/test inclusive date ranges from configuration."""
    specs: dict[str, SplitSpec] = {}
    for name in ("train", "val", "test"):
        start_str, end_str = splits_cfg[name]
        specs[name] = SplitSpec(
            name=name,
            start=pd.Timestamp(start_str).normalize(),
            end=pd.Timestamp(end_str).normalize(),
        )
    return specs


def assign_split_indices(
    dates: pd.DatetimeIndex,
    specs: dict[str, SplitSpec],
) -> dict[str, np.ndarray]:
    """Return sorted integer indices belonging to each chronological split."""
    norm_dates = pd.to_datetime(dates).normalize()
    indices: dict[str, np.ndarray] = {}
    for name, spec in specs.items():
        mask = (norm_dates >= spec.start) & (norm_dates <= spec.end)
        indices[name] = np.flatnonzero(mask)
    return indices


def build_consecutive_windows(
    dates: pd.DatetimeIndex,
    split_indices: np.ndarray,
    history_days: int = 3,
    horizon_days: int = 10,
) -> list[tuple[int, int]]:
    """Build (history_start_idx, target_end_idx) pairs within one split without gap bridging.

    A window starting at `i` covers:
      - history: indices `[i, ..., i + history_days - 1]`
      - targets: indices `[i + history_days, ..., i + history_days + horizon_days - 1]`
    Every index in `[i .. i + history_days + horizon_days - 1]` must belong to
    `split_indices` and represent strictly consecutive calendar days (`diff == 1 day`).
    """
    if history_days < 1 or horizon_days < 1:
        raise ValueError("history_days and horizon_days must be >= 1")

    norm_dates = pd.to_datetime(dates).normalize()
    total_len = history_days + horizon_days
    idx_set = set(int(x) for x in split_indices)
    sorted_idx = sorted(idx_set)
    windows: list[tuple[int, int]] = []

    for start_idx in sorted_idx:
        end_idx = start_idx + total_len - 1
        if any((k not in idx_set) for k in range(start_idx, end_idx + 1)):
            continue
        window_dates = norm_dates[start_idx : end_idx + 1]
        diffs = np.diff(window_dates.values).astype("timedelta64[D]").astype(int)
        if np.all(diffs == 1):
            windows.append((start_idx, end_idx))
    return windows


def assert_no_leakage(
    windows_by_split: dict[str, list[tuple[int, int]]],
    dates: pd.DatetimeIndex,
    history_days: int = 3,
) -> None:
    """Verify strict chronological separation, no shared dates, and no gap bridging."""
    norm_dates = pd.to_datetime(dates).normalize()
    date_sets: dict[str, set[pd.Timestamp]] = {}

    for split_name, windows in windows_by_split.items():
        s_dates: set[pd.Timestamp] = set()
        for start_idx, end_idx in windows:
            if end_idx - start_idx + 1 <= history_days:
                raise AssertionError(f"Invalid window length in {split_name}: {(start_idx, end_idx)}")
            span = norm_dates[start_idx : end_idx + 1]
            diffs = np.diff(span.values).astype("timedelta64[D]").astype(int)
            if not np.all(diffs == 1):
                raise AssertionError(f"Non-consecutive dates bridged in {split_name}: {(start_idx, end_idx)}")
            s_dates.update(span)
        date_sets[split_name] = s_dates

    for a, b in (("train", "val"), ("val", "test"), ("train", "test")):
        if a in date_sets and b in date_sets and date_sets[a] and date_sets[b]:
            overlap = date_sets[a].intersection(date_sets[b])
            if overlap:
                raise AssertionError(f"Date leakage between {a} and {b}: {len(overlap)} overlapping dates")
            if max(date_sets[a]) >= min(date_sets[b]):
                raise AssertionError(
                    f"Chronological order violated between {a} (max={max(date_sets[a])}) and {b} (min={min(date_sets[b])})"
                )


def compute_train_only_stats(
    data: np.ndarray,
    train_indices: np.ndarray,
    channels: tuple[str, ...],
) -> dict[str, Any]:
    """Compute per-channel mean/std strictly on the training split indices."""
    if len(train_indices) == 0:
        raise ValueError("train_indices must not be empty")
    train_slice = np.asarray(data[train_indices], dtype=np.float64)
    return {
        "channels": list(channels),
        "train_sample_count": int(len(train_indices)),
        "mean": [float(x) for x in train_slice.mean(axis=(0, 2, 3))],
        "std": [float(x) for x in train_slice.std(axis=(0, 2, 3))],
    }

