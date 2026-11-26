"""Official and custom intervention presets for Monsoon Twin.

Strict adherence to PRD v3 Section 20:
- Bay of Bengal (warm_ocean): lat 8..20 (rows 2..13), lon 82..94 (cols 17..28), 144 cells.
  Channel 0: +3.0 K, Channel 5: +0.15 * unperturbed final input tcwv.
- Arabian Sea (monsoon_stall): lat 8..20 (rows 2..13), lon 65..75 (cols 0..9), 120 cells.
  Channel 2: -0.4 * final u10, Channel 3: -0.4 * final v10.
- Null shock: All zeros [6, 32, 36].
- Custom box intervention builder with rectangle geometry.
"""

from __future__ import annotations

from typing import Any
import numpy as np

from contracts.engine import (
    LATITUDES,
    LONGITUDES,
    NUM_CHANNELS,
    NUM_LATS,
    NUM_LONS,
)


def create_null_preset() -> np.ndarray:
    """Return zero perturbation tensor [6, 32, 36]."""
    return np.zeros((NUM_CHANNELS, NUM_LATS, NUM_LONS), dtype=np.float32)


def create_bay_preset(last_day_history: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
    """Create official Bay of Bengal warm_ocean perturbation.

    Args:
        last_day_history: [6, 32, 36] float32 tensor of the last observed day.

    Returns:
        tuple of (delta_tensor, metadata_dict)
    """
    assert last_day_history.shape == (NUM_CHANNELS, NUM_LATS, NUM_LONS)
    delta = create_null_preset()

    # Latitudes 8..20 inclusive: indices rows 2..13 (12 rows)
    # Longitudes 82..94 inclusive: indices cols 17..28 (12 cols)
    # Total selected cells: 12 * 12 = 144 cells
    r_slice = slice(2, 14)
    c_slice = slice(17, 29)

    delta[0, r_slice, c_slice] = 3.0
    delta[5, r_slice, c_slice] = 0.15 * last_day_history[5, r_slice, c_slice]

    meta = {
        "preset_id": "bay_warm_ocean",
        "name": "Bay of Bengal (Warm Ocean)",
        "lat_range": [8.0, 20.0],
        "lon_range": [82.0, 94.0],
        "rows": [2, 13],
        "cols": [17, 28],
        "cell_count": 144,
        "description": "Channel 0 (+3.0 K 2m air temperature) and Channel 5 (+15% TCWV) over Bay of Bengal.",
    }
    return delta, meta


def create_arabian_preset(last_day_history: np.ndarray) -> tuple[np.ndarray, dict[str, Any]]:
    """Create official Arabian Sea monsoon_stall perturbation.

    Args:
        last_day_history: [6, 32, 36] float32 tensor of the last observed day.

    Returns:
        tuple of (delta_tensor, metadata_dict)
    """
    assert last_day_history.shape == (NUM_CHANNELS, NUM_LATS, NUM_LONS)
    delta = create_null_preset()

    # Latitudes 8..20 inclusive: indices rows 2..13 (12 rows)
    # Longitudes 65..75 inclusive: indices cols 0..9 (10 cols)
    # Total selected cells: 12 * 10 = 120 cells
    r_slice = slice(2, 14)
    c_slice = slice(0, 10)

    delta[2, r_slice, c_slice] = -0.4 * last_day_history[2, r_slice, c_slice]
    delta[3, r_slice, c_slice] = -0.4 * last_day_history[3, r_slice, c_slice]

    meta = {
        "preset_id": "arabian_monsoon_stall",
        "name": "Arabian Sea (Monsoon Stall)",
        "lat_range": [8.0, 20.0],
        "lon_range": [65.0, 75.0],
        "rows": [2, 13],
        "cols": [0, 9],
        "cell_count": 120,
        "description": "Channel 2 (u10) and Channel 3 (v10) reduced by 40% (monsoon stall) over Arabian Sea.",
    }
    return delta, meta


def create_custom_box_preset(
    lat_min: float,
    lat_max: float,
    lon_min: float,
    lon_max: float,
    channel_idx: int,
    delta_val: float,
    is_relative: bool = False,
    last_day_history: np.ndarray | None = None,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Create a rectangular intervention box over user-selected coordinates.

    Args:
        lat_min, lat_max: Latitude bounds in degrees North (6.5 to 37.5)
        lon_min, lon_max: Longitude bounds in degrees East (65.5 to 100.5)
        channel_idx: Target channel index (0..5)
        delta_val: Physical change or relative fraction
        is_relative: If True, delta_val is multiplied by unperturbed last day
        last_day_history: Required if is_relative is True

    Returns:
        tuple of (delta_tensor, metadata_dict)
    """
    if not (0 <= channel_idx < NUM_CHANNELS):
        raise ValueError(f"Invalid channel_idx {channel_idx}, must be 0..5")

    # Map continuous lat/lon bounds to inclusive grid indices
    lat_arr = np.array(LATITUDES)
    lon_arr = np.array(LONGITUDES)

    row_mask = (lat_arr >= lat_min - 1e-4) & (lat_arr <= lat_max + 1e-4)
    col_mask = (lon_arr >= lon_min - 1e-4) & (lon_arr <= lon_max + 1e-4)

    row_indices = np.where(row_mask)[0]
    col_indices = np.where(col_mask)[0]

    if len(row_indices) == 0 or len(col_indices) == 0:
        raise ValueError("Selected bounding box contains zero grid cells")

    r_start, r_end = int(row_indices[0]), int(row_indices[-1])
    c_start, c_end = int(col_indices[0]), int(col_indices[-1])

    delta = create_null_preset()
    r_slice = slice(r_start, r_end + 1)
    c_slice = slice(c_start, c_end + 1)

    if is_relative:
        if last_day_history is None:
            raise ValueError("last_day_history must be provided for relative perturbations")
        delta[channel_idx, r_slice, c_slice] = delta_val * last_day_history[channel_idx, r_slice, c_slice]
    else:
        delta[channel_idx, r_slice, c_slice] = delta_val

    cell_count = (r_end - r_start + 1) * (c_end - c_start + 1)
    meta = {
        "preset_id": "custom",
        "name": "Custom Intervention",
        "lat_range": [float(lat_arr[r_start]), float(lat_arr[r_end])],
        "lon_range": [float(lon_arr[c_start]), float(lon_arr[c_end])],
        "rows": [r_start, r_end],
        "cols": [c_start, c_end],
        "cell_count": cell_count,
        "channel_idx": channel_idx,
        "delta_val": delta_val,
        "is_relative": is_relative,
    }
    return delta, meta
