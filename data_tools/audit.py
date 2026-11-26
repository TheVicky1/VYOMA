"""Audit the delivered Monsoon Twin NetCDF dataset and stats.json."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xarray as xr

EXPECTED_CHANNELS = ("t2m", "tp", "u10", "v10", "msl", "tcwv")
EXPECTED_STATIC = ("land_sea_mask", "orography_m")
EXPECTED_LAT = np.arange(6.5, 37.5 + 1e-9, 1.0, dtype=np.float64)
EXPECTED_LON = np.arange(65.5, 100.5 + 1e-9, 1.0, dtype=np.float64)


def compute_sha256(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Return lowercase hex SHA256 digest for a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def _extract_dates(time_values: np.ndarray) -> pd.DatetimeIndex:
    """Convert NetCDF time coordinate values to normalized UTC-naive daily dates."""
    return pd.to_datetime(time_values).normalize()


def inspect_netcdf(
    nc_path: Path,
    stats_path: Path,
    expected_nc_sha256: str | None = None,
    expected_stats_sha256: str | None = None,
) -> dict[str, Any]:
    """Inspect NetCDF dimensions, coordinates, continuity, finiteness, and stats alignment."""
    nc_path = Path(nc_path)
    stats_path = Path(stats_path)

    if not nc_path.is_file():
        raise FileNotFoundError(f"NetCDF dataset not found: {nc_path}")
    if not stats_path.is_file():
        raise FileNotFoundError(f"stats.json not found: {stats_path}")

    nc_sha256 = compute_sha256(nc_path)
    stats_sha256 = compute_sha256(stats_path)
    stats_obj = json.loads(stats_path.read_text(encoding="utf-8"))

    with xr.open_dataset(nc_path) as ds:
        dims = {k: int(v) for k, v in ds.sizes.items()}
        data_vars = {
            name: {
                "dims": list(var.dims),
                "shape": [int(s) for s in var.shape],
                "dtype": str(var.dtype),
                "attrs": {k: str(v) for k, v in var.attrs.items()},
            }
            for name, var in ds.data_vars.items()
        }
        coords_meta = {
            name: {
                "dims": list(coord.dims),
                "shape": [int(s) for s in coord.shape],
                "dtype": str(coord.dtype),
                "attrs": {k: str(v) for k, v in coord.attrs.items()},
            }
            for name, coord in ds.coords.items()
        }

        if "data" not in ds.data_vars or "static" not in ds.data_vars:
            raise ValueError(f"Expected 'data' and 'static' variables, found {list(ds.data_vars)}")

        data_da = ds["data"]
        static_da = ds["static"]

        lat = np.asarray(ds["lat"].values, dtype=np.float64)
        lon = np.asarray(ds["lon"].values, dtype=np.float64)
        dates = _extract_dates(ds["time"].values)

        channel_labels = (
            [str(x) for x in ds["channel"].values]
            if "channel" in ds.coords
            else []
        )
        static_labels = (
            [str(x) for x in ds["static_channel"].values]
            if "static_channel" in ds.coords
            else []
        )

        # Continuity & duplicates
        duplicate_dates = int(dates.duplicated().sum())
        is_monotonic = bool(dates.is_monotonic_increasing)
        expected_range = pd.date_range(dates.min(), dates.max(), freq="D")
        missing_dates = [d.strftime("%Y-%m-%d") for d in expected_range.difference(dates)]

        # Load arrays as float32 for numeric audit
        data_arr = np.asarray(data_da.values, dtype=np.float32)
        static_arr = np.asarray(static_da.values, dtype=np.float32)

        dynamic_nan_count = int(np.isnan(data_arr).sum())
        dynamic_inf_count = int(np.isinf(data_arr).sum())
        static_nan_count = int(np.isnan(static_arr).sum())
        static_inf_count = int(np.isinf(static_arr).sum())

        channel_stats_derived: dict[str, dict[str, float]] = {}
        for idx, ch_name in enumerate(channel_labels or list(EXPECTED_CHANNELS)):
            sl = data_arr[:, idx, :, :]
            channel_stats_derived[ch_name] = {
                "min": float(np.min(sl)),
                "max": float(np.max(sl)),
                "mean": float(np.mean(sl, dtype=np.float64)),
                "std": float(np.std(sl, dtype=np.float64)),
            }

        static_stats_derived: dict[str, dict[str, float]] = {}
        for idx, st_name in enumerate(static_labels or list(EXPECTED_STATIC)):
            sl = static_arr[idx, :, :]
            static_stats_derived[st_name] = {
                "min": float(np.min(sl)),
                "max": float(np.max(sl)),
                "mean": float(np.mean(sl, dtype=np.float64)),
                "std": float(np.std(sl, dtype=np.float64)),
            }

        # Compare derived stats with stats.json
        supplied_channels = stats_obj.get("channels", [])
        supplied_mean = stats_obj.get("mean", [])
        supplied_std = stats_obj.get("std", [])
        mean_close = bool(
            len(supplied_mean) == len(EXPECTED_CHANNELS)
            and all(
                np.isclose(channel_stats_derived[ch]["mean"], float(m), rtol=1e-4, atol=1e-4)
                for ch, m in zip(supplied_channels, supplied_mean)
                if ch in channel_stats_derived
            )
        )
        std_close = bool(
            len(supplied_std) == len(EXPECTED_CHANNELS)
            and all(
                np.isclose(channel_stats_derived[ch]["std"], float(s), rtol=1e-4, atol=1e-4)
                for ch, s in zip(supplied_channels, supplied_std)
                if ch in channel_stats_derived
            )
        )

        checks = {
            "nc_sha256_match": (
                nc_sha256 == expected_nc_sha256 if expected_nc_sha256 else None
            ),
            "stats_sha256_match": (
                stats_sha256 == expected_stats_sha256 if expected_stats_sha256 else None
            ),
            "data_dims_match": list(data_da.dims) == ["time", "channel", "lat", "lon"],
            "static_dims_match": list(static_da.dims) == ["static_channel", "lat", "lon"],
            "grid_shape_match": data_arr.shape[2:] == (32, 36) and static_arr.shape[1:] == (32, 36),
            "lat_exact_match": bool(lat.shape == EXPECTED_LAT.shape and np.allclose(lat, EXPECTED_LAT, atol=1e-6)),
            "lon_exact_match": bool(lon.shape == EXPECTED_LON.shape and np.allclose(lon, EXPECTED_LON, atol=1e-6)),
            "lat_south_to_north": bool(np.all(np.diff(lat) > 0)),
            "lon_west_to_east": bool(np.all(np.diff(lon) > 0)),
            "channel_order_match": tuple(channel_labels) == EXPECTED_CHANNELS,
            "static_order_match": tuple(static_labels) == EXPECTED_STATIC,
            "all_finite_dynamic": dynamic_nan_count == 0 and dynamic_inf_count == 0,
            "all_finite_static": static_nan_count == 0 and static_inf_count == 0,
            "no_duplicate_dates": duplicate_dates == 0,
            "no_missing_dates": len(missing_dates) == 0,
            "monotonic_dates": is_monotonic,
            "tp_nonnegative": channel_stats_derived.get("tp", {}).get("min", -1.0) >= 0.0,
            "t2m_in_valid_bounds": (
                233.15 <= channel_stats_derived.get("t2m", {}).get("min", 0.0)
                and channel_stats_derived.get("t2m", {}).get("max", 999.0) <= 333.15
            ),
            "tcwv_nonnegative": channel_stats_derived.get("tcwv", {}).get("min", -1.0) >= 0.0,
            "stats_channels_match": tuple(supplied_channels) == EXPECTED_CHANNELS,
            "stats_mean_close": mean_close,
            "stats_std_close": std_close,
        }

        return {
            "files": {
                "nc_path": str(nc_path),
                "nc_bytes": nc_path.stat().st_size,
                "nc_sha256": nc_sha256,
                "stats_path": str(stats_path),
                "stats_bytes": stats_path.stat().st_size,
                "stats_sha256": stats_sha256,
            },
            "dimensions": dims,
            "data_vars": data_vars,
            "coords": coords_meta,
            "time_coverage": {
                "count": int(len(dates)),
                "start": dates.min().strftime("%Y-%m-%d"),
                "end": dates.max().strftime("%Y-%m-%d"),
                "duplicate_count": duplicate_dates,
                "missing_count": len(missing_dates),
                "missing_dates_sample": missing_dates[:10],
                "monotonic_increasing": is_monotonic,
            },
            "grid": {
                "lat_min": float(lat.min()),
                "lat_max": float(lat.max()),
                "lon_min": float(lon.min()),
                "lon_max": float(lon.max()),
            },
            "channels": channel_labels,
            "static_channels": static_labels,
            "finiteness": {
                "dynamic_nan_count": dynamic_nan_count,
                "dynamic_inf_count": dynamic_inf_count,
                "static_nan_count": static_nan_count,
                "static_inf_count": static_inf_count,
            },
            "derived_dynamic_stats": channel_stats_derived,
            "derived_static_stats": static_stats_derived,
            "supplied_stats_json": stats_obj,
            "checks": checks,
        }

