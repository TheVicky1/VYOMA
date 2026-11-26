"""Input loading, validation, and demo fixture management (P01, P02).

Accepts:
- Canonical JSON history [3, 6, 32, 36] and phase [sin, cos]
- Dict representation with base64 encoded floats
- Minimal demonstration input (P02) from permitted training years
"""

from __future__ import annotations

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
import json
from pathlib import Path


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
    fixture = json.loads((Path(__file__).resolve().parents[1] / 'demo_inputs/sample_initial_state.json').read_text())
    history, phase, steps = validate_user_input(fixture)
    prov = fixture['provenance']
    return history, phase, steps, {'dates': prov['dates'], 'provenance': prov['source'], 'dataset': prov['source'], 'sample_id': 'bundled_training_sample'}


def load_netcdf_payload(encoded):
    """Read a bounded three-day NetCDF upload, never regrid or infer units."""
    import base64
    import tempfile
    import xarray as xr
    from contracts.engine import CHANNELS, LATITUDES, LONGITUDES
    if not isinstance(encoded,str) or len(encoded)>12*1024*1024:
        raise ValueError('NetCDF upload too large')
    raw=base64.b64decode(encoded,validate=True)
    if len(raw)>8*1024*1024 or not raw.startswith((b'CDF', b'\x89HDF\r\n\x1a\n')):
        raise ValueError('Expected NetCDF file under 8 MiB')
    with tempfile.TemporaryDirectory() as td:
        file_path = Path(td) / "upload.nc"
        file_path.write_bytes(raw)
        with xr.open_dataset(file_path) as ds:
            if ds.sizes.get('time')!=3 or tuple(ds['data'].dims)!=('time','channel','lat','lon'):
                raise ValueError('Select exactly three consecutive days and official dimensions')
            if ds.channel.values.tolist()!=CHANNELS or not np.array_equal(ds.lat.values,LATITUDES) or not np.array_equal(ds.lon.values,LONGITUDES):
                raise ValueError('Grid or channels mismatch')
            units=ds['data'].attrs.get('units','')
            required=('t2m K','tp mm/day','u10 m/s','v10 m/s','msl Pa','tcwv kg/m2')
            if any(unit not in units.split(' | ') for unit in required):
                raise ValueError('Explicit official physical units required')
            dates=[str(x)[:10] for x in ds.time.values]
            from datetime import date
            ordinal=date.fromisoformat(dates[-1]).timetuple().tm_yday
            phase=[float(np.sin(2*np.pi*ordinal/365)),float(np.cos(2*np.pi*ordinal/365))]
            history=ds['data'].values.astype('f4')
    return {'init_states':history.tolist(),'doy_sincos':phase,'observed_dates':dates,'provenance':'User uploaded three-day NetCDF'}
