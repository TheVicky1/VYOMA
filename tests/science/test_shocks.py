"""Unit & differential tests for V4-B official shock causality evaluation."""

from __future__ import annotations

from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

from evaluation.official_ref import (
    BOX_ARABIAN_SEA,
    BOX_BAY_OF_BENGAL,
    STD_DEFAULT,
    box_mask,
    causality_checks,
    causality_points,
    make_shock,
    near_mask,
    null_consistent,
)
from evaluation.shocks import run_shock_benchmark
from inference.engine import load_engine
from inference.validation import PhysicalStabilityError, validate_physical_output

REPO_ROOT = Path(__file__).resolve().parents[2]
KIT_REF = (REPO_ROOT / ".." / "monsoon-data" / "kit-ref").resolve()


def _sample_hist() -> np.ndarray:
    rng = np.random.default_rng(11)
    h = np.zeros((3, 6, 32, 36), dtype=np.float32)
    h[:, 0] = rng.uniform(285.0, 305.0, size=(3, 32, 36))
    h[:, 1] = rng.uniform(0.0, 10.0, size=(3, 32, 36))
    h[:, 2] = rng.normal(1.0, 3.0, size=(3, 32, 36))
    h[:, 3] = rng.normal(-0.5, 2.5, size=(3, 32, 36))
    h[:, 4] = rng.uniform(100400.0, 101400.0, size=(3, 32, 36))
    h[:, 5] = rng.uniform(20.0, 50.0, size=(3, 32, 36))
    return h


def test_official_bay_and_arabian_masks_exact() -> None:
    bay = box_mask(BOX_BAY_OF_BENGAL)
    arabian = box_mask(BOX_ARABIAN_SEA)
    assert int(bay.sum()) == 144
    assert int(arabian.sum()) == 120
    # Bay: rows 2..13, cols 17..28
    assert bay[2:14, 17:29].all() and int(bay[2:14, 17:29].sum()) == 144
    # Arabian: rows 2..13, cols 0..9
    assert arabian[2:14, 0:10].all() and int(arabian[2:14, 0:10].sum()) == 120


def test_make_shock_exact_deltas_and_unchanged_channels() -> None:
    hist = _sample_hist()
    last = hist[-1]
    bay_d = make_shock("warm_ocean", last)
    bay_m = box_mask(BOX_BAY_OF_BENGAL)
    assert np.allclose(bay_d[0][bay_m], 3.0)
    assert np.allclose(bay_d[5][bay_m], 0.15 * last[5][bay_m])
    assert np.all(bay_d[[1, 2, 3, 4]] == 0.0)
    assert np.all(bay_d[:, ~bay_m] == 0.0)

    arab_d = make_shock("monsoon_stall", last)
    arab_m = box_mask(BOX_ARABIAN_SEA)
    assert np.allclose(arab_d[2][arab_m], -0.4 * last[2][arab_m])
    assert np.allclose(arab_d[3][arab_m], -0.4 * last[3][arab_m])
    assert np.all(arab_d[[0, 1, 4, 5]] == 0.0)
    assert np.all(arab_d[:, ~arab_m] == 0.0)

    null_d = make_shock("null", last)
    assert np.all(null_d == 0.0)


def test_engine_applies_shock_once_to_final_frame_and_preserves_caller_history() -> None:
    eng = load_engine(REPO_ROOT / "artifacts", device="cpu")
    hist = _sample_hist()
    hist_orig = hist.copy()
    phase = np.array([0.3, 0.9539392], dtype=np.float32)
    delta_bay = make_shock("warm_ocean", hist[-1])
    delta_null = make_shock("null", hist[-1])

    base = eng.rollout(hist, phase, 10, delta_physical=None)
    zero = eng.rollout(hist, phase, 10, delta_physical=delta_null)
    shocked = eng.rollout(hist, phase, 10, delta_physical=delta_bay)
    base_again = eng.rollout(hist, phase, 10, delta_physical=None)

    assert np.array_equal(hist, hist_orig)
    assert np.array_equal(base, zero)
    assert np.array_equal(base, base_again)
    assert null_consistent(base, zero, STD_DEFAULT)
    assert not np.array_equal(base, shocked)


def test_nonfinite_forecast_fails_safely() -> None:
    bad = np.zeros((2, 6, 32, 36), dtype=np.float32)
    bad[0, 0] = 290.0
    bad[1, 0, 0, 0] = np.nan
    with pytest.raises(PhysicalStabilityError):
        validate_physical_output(bad)


def test_shock_benchmark_rejects_test_split_and_tracks_failed_windows(tmp_path: Path) -> None:
    import xarray as xr

    with pytest.raises(PermissionError):
        run_shock_benchmark(Path("x.nc"), REPO_ROOT / "artifacts", {}, split_name="test", allow_test=False)

    dates = pd.date_range("2018-01-01", "2018-01-16", freq="D")
    data = np.zeros((len(dates), 6, 32, 36), dtype=np.float32)
    data[:, 0] = 295.0
    data[:, 4] = 101000.0
    data[:, 5] = 30.0
    data[3, 0, 0, 0] = np.nan  # contaminates windows covering day 3
    static = np.zeros((2, 32, 36), dtype=np.float32)

    nc_path = tmp_path / "shock_synth.nc"
    xr.Dataset(
        {"data": (["time", "channel", "lat", "lon"], data), "static": (["static_channel", "lat", "lon"], static)},
        coords={"time": dates, "channel": ["t2m", "tp", "u10", "v10", "msl", "tcwv"], "static_channel": ["land_sea_mask", "orography_m"], "lat": np.arange(6.5, 38.0), "lon": np.arange(65.5, 101.0)},
    ).to_netcdf(nc_path)

    splits_cfg = {"train": ["2018-01-01", "2018-01-02"], "val": ["2018-01-01", "2018-01-16"], "test": ["2020-01-01", "2021-12-31"]}
    rep = run_shock_benchmark(nc_path, REPO_ROOT / "artifacts", splits_cfg, split_name="val", allow_test=False)
    assert rep["dataset_split_hashes"]["window_count_total"] == 4
    assert rep["dataset_split_hashes"]["window_count_failed"] == 3
    assert rep["dataset_split_hashes"]["window_count_succeeded"] == 1
    assert len(rep["failed_windows"]) == 3


@pytest.mark.skipif(not (KIT_REF / "monsoon_r1" / "scoring.py").is_file(), reason="Pinned kit reference not present")
def test_differential_shock_helpers_match_pinned_kit() -> None:
    if str(KIT_REF) not in sys.path:
        sys.path.insert(0, str(KIT_REF))
    from monsoon_r1 import scoring as os_  # type: ignore

    rng = np.random.default_rng(99)
    last = rng.uniform(1.0, 10.0, size=(6, 32, 36)).astype(np.float32)
    assert np.array_equal(near_mask(BOX_BAY_OF_BENGAL), os_.near_mask(os_.BOX_BAY_OF_BENGAL))
    assert np.array_equal(make_shock("warm_ocean", last), os_.make_shock("warm_ocean", last, STD_DEFAULT))
    assert np.array_equal(make_shock("monsoon_stall", last), os_.make_shock("monsoon_stall", last, STD_DEFAULT))

    base = rng.normal(0.0, 1.0, size=(10, 6, 32, 36)).astype(np.float32)
    shock = base.copy()
    shock[:, :, 4:10, 19:25] += 0.5
    c_our = causality_checks(base, shock, BOX_BAY_OF_BENGAL, STD_DEFAULT)
    c_off = os_.causality_checks(base, shock, os_.BOX_BAY_OF_BENGAL, STD_DEFAULT)
    for k in ("finite", "nonzero", "localized", "propagates", "stable", "no_teleport"):
        assert c_our[k] == c_off[k]
    for k in ("near_frac_day1", "far_frac_max"):
        assert np.isclose(c_our[k], c_off[k], atol=1e-6)
    assert np.isclose(causality_points([c_our], True), os_.causality_points([c_off], True))

