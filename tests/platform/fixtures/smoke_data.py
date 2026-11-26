"""Synthetic smoke fixtures for platform & integration testing."""

import base64
import numpy as np

from contracts.engine import (
    CONTEXT_STEPS,
    NUM_CHANNELS,
    NUM_LATS,
    NUM_LONS,
)


def get_valid_history() -> np.ndarray:
    """Generate realistic physical history [3, 6, 32, 36]."""
    hist = np.zeros((CONTEXT_STEPS, NUM_CHANNELS, NUM_LATS, NUM_LONS), dtype=np.float32)
    # Channel 0: t2m (K) ~ 298.15
    hist[:, 0, :, :] = 298.15
    # Channel 1: tp (mm/day) ~ 5.0
    hist[:, 1, :, :] = 5.0
    # Channel 2: u10 (m/s) ~ 3.0
    hist[:, 2, :, :] = 3.0
    # Channel 3: v10 (m/s) ~ 2.0
    hist[:, 3, :, :] = 2.0
    # Channel 4: msl (Pa) ~ 101325.0
    hist[:, 4, :, :] = 101325.0
    # Channel 5: tcwv (kg/m^2) ~ 40.0
    hist[:, 5, :, :] = 40.0
    return hist


def get_valid_phase() -> list[float]:
    """Sample phase [sin, cos] for day of year."""
    # Approx day 180 (mid-year monsoon)
    doy = 180
    angle = 2.0 * np.pi * doy / 365.0
    return [float(np.sin(angle)), float(np.cos(angle))]


def get_official_shock(shock_type: str, last_day_history: np.ndarray) -> np.ndarray:
    """Construct exact official physical perturbation tensor [6, 32, 36]."""
    delta = np.zeros((NUM_CHANNELS, NUM_LATS, NUM_LONS), dtype=np.float32)

    if shock_type == "bay":
        # Bay of Bengal: lat 8..20 (rows 2..13), lon 82..94 (cols 17..28), 144 cells
        # warm_ocean: t2m +3.0 K, tcwv +0.15 * unperturbed final input tcwv
        r_slice = slice(2, 14)
        c_slice = slice(17, 29)
        delta[0, r_slice, c_slice] = 3.0
        delta[5, r_slice, c_slice] = 0.15 * last_day_history[5, r_slice, c_slice]

    elif shock_type == "arabian":
        # Arabian Sea: lat 8..20 (rows 2..13), lon 65..75 (cols 0..9), 120 cells
        # monsoon_stall: u10 -0.4 * final u10, v10 -0.4 * final v10
        r_slice = slice(2, 14)
        c_slice = slice(0, 10)
        delta[2, r_slice, c_slice] = -0.4 * last_day_history[2, r_slice, c_slice]
        delta[3, r_slice, c_slice] = -0.4 * last_day_history[3, r_slice, c_slice]

    elif shock_type == "null":
        pass  # All zeros
    else:
        raise ValueError(f"Unknown shock type {shock_type}")

    return delta


def encode_b64_dict(tensor: np.ndarray) -> dict:
    """Helper to convert numpy tensor to b64 dict format."""
    contiguous = np.ascontiguousarray(tensor, dtype="<f4")
    b64_str = base64.b64encode(contiguous.tobytes()).decode("ascii")
    return {"b64": b64_str, "shape": list(tensor.shape)}
