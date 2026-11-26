"""Split-isolated dataset and window loading for evaluation."""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xarray as xr

from data_tools.audit import compute_sha256
from data_tools.splits import (
    assert_no_leakage,
    assign_split_indices,
    build_consecutive_windows,
    parse_split_specs,
)


@dataclass(frozen=True)
class EvalDataset:
    """Loaded climate archive with verified split indices and SHA256."""

    data_phys: np.ndarray
    dates: pd.DatetimeIndex
    split_indices: dict[str, np.ndarray]
    nc_sha256: str


def load_eval_dataset(nc_path: Path, splits_cfg: dict[str, Any]) -> EvalDataset:
    """Load NetCDF physical data and compute chronological split indices."""
    nc_path = Path(nc_path)
    nc_sha = compute_sha256(nc_path)
    with xr.open_dataset(nc_path) as ds:
        data_phys = np.asarray(ds["data"].values, dtype=np.float32)
        dates = pd.to_datetime(ds["time"].values).normalize()

    specs = parse_split_specs(splits_cfg)
    split_indices = assign_split_indices(dates, specs)
    return EvalDataset(
        data_phys=data_phys,
        dates=dates,
        split_indices=split_indices,
        nc_sha256=nc_sha,
    )


def build_eval_windows(
    dataset: EvalDataset,
    split_name: str,
    history_days: int = 3,
    horizon_days: int = 10,
) -> list[tuple[int, int]]:
    """Build non-leaking consecutive windows strictly inside `split_name`."""
    if split_name not in dataset.split_indices:
        raise ValueError(f"Unknown split {split_name!r}")
    windows = build_consecutive_windows(
        dataset.dates,
        dataset.split_indices[split_name],
        history_days=history_days,
        horizon_days=horizon_days,
    )
    assert_no_leakage({split_name: windows}, dataset.dates, history_days=history_days)
    return windows


def phase_for_date(ts: pd.Timestamp) -> np.ndarray:
    """Compute [sin, cos] seasonal phase using fixed 365-day denominator."""
    doy = int(ts.day_of_year)
    angle = 2.0 * math.pi * doy / 365.0
    return np.array([math.sin(angle), math.cos(angle)], dtype=np.float32)

