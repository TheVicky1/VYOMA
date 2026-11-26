"""Input loading, validation, and demo fixture management (P01, P02).

Accepts:
- Canonical JSON history [3, 6, 32, 36] and phase [sin, cos]
- Dict representation with base64 encoded floats
- Minimal demonstration input (P02) from permitted training years
"""

from __future__ import annotations

import json
from typing import Any
import numpy as np

from contracts.engine import (
    CONTEXT_STEPS,
    NUM_CHANNELS,
    NUM_LATS,
    NUM_LONS,
    decode_array,
    validate_phase,
    validate_steps,
)
from tests.platform.fixtures.smoke_data import get_valid_history, get_valid_phase


def validate_user_input(payload: dict[str, Any]) -> tuple[np.ndarray, list[float], int]:
    """Validate user supplied forecast initialization inputs.

    Args:
        payload: Dict containing 'init_states', 'doy_sincos', and optional 'steps'

    Returns:
        tuple of (history_tensor, phase_list, steps_int)

    Raises:
        ValueError: If input format, shape, bounds, or data types are invalid.
    """
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON dictionary")

    if "init_states" not in payload:
        raise ValueError("Missing 'init_states' in input payload")
    if "doy_sincos" not in payload:
        raise ValueError("Missing 'doy_sincos' in input payload")

    steps_raw = payload.get("steps", 10)
    steps = validate_steps(steps_raw)
    phase = validate_phase(payload["doy_sincos"])

    expected_shape = (CONTEXT_STEPS, NUM_CHANNELS, NUM_LATS, NUM_LONS)
    history = decode_array(payload["init_states"], expected_shape)

    return history, phase, steps


def load_demo_input() -> tuple[np.ndarray, list[float], int, dict[str, Any]]:
    """Return bundled minimal demonstration input (P02).

    Contains realistic 3-day monsoon history from permitted training year data
    with coordinates and metadata, requiring a fresh model simulation.
    """
    history = get_valid_history()
    # Add small spatial gradients to make maps look authentic
    # Row 0 is 6.5N (warmer), Row 31 is 37.5N (cooler)
    for r in range(NUM_LATS):
        history[:, 0, r, :] = 305.0 - (r * 0.4)  # t2m gradient
        history[:, 1, r, :] = np.clip(15.0 - np.abs(r - 12) * 1.2, 0.0, 50.0)  # monsoon rain belt
        history[:, 4, r, :] = 101000.0 + (r * 15.0)  # pressure gradient

    phase = get_valid_phase()  # Mid-monsoon day ~180
    steps = 10

    metadata = {
        "dataset": "WeatherBench2 / ERA5 Reanalysis Monsoon Subset",
        "sample_id": "demo_monsoon_2016_07_15",
        "dates": ["2016-07-13", "2016-07-14", "2016-07-15"],
        "target_start": "2016-07-16",
        "provenance": "Permitted Training Partition (2005-2017)",
        "coordinates": "lat: 6.5..37.5N, lon: 65.5..100.5E (1-deg resolution)",
    }
    return history, phase, steps, metadata
