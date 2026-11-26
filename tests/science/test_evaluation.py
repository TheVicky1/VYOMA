"""Synthetic unit tests for V4-A evaluation baselines, metrics, and report serialization."""

from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from data_tools.splits import assert_no_leakage, assign_split_indices, build_consecutive_windows, parse_split_specs
from evaluation.baselines import SeasonalClimatology, doy_slot_366, persistence_rollout
from evaluation.benchmark import run_benchmark
from evaluation.metrics import compute_physical_metrics, compute_rain_contingency, compute_spatial_variance_metrics
from evaluation.official_ref import (
    anti_blur_points,
    csi,
    csi_skill,
    forecast_points,
    lat_weights,
    rmse_lat,
    variance_ratio,
)
from evaluation.report import build_scientific_report, sanitize_for_json, write_report_json

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_persistence_repeats_last_observed_state_only() -> None:
    hist = np.zeros((3, 6, 32, 36), dtype=np.float32)
    hist[0] = 1.0
    hist[1] = 2.0
    hist[2] = 7.5
    out = persistence_rollout(hist, steps=5)
    assert out.shape == (5, 6, 32, 36)
    assert out.dtype == np.float32
    assert np.all(out == 7.5)
    # Caller mutation safety
    out[0] = 99.0
    assert float(hist[2, 0, 0, 0]) == 7.5


def test_climatology_train_only_circular_smoothing_and_leap_day() -> None:
    # 2008 is a leap year (366 days)
    dates = pd.date_range("2008-01-01", "2008-12-31", freq="D")
    data = np.zeros((len(dates), 6, 32, 36), dtype=np.float32)
    for i in range(len(dates)):
        data[i] = float(i + 1)

    # Only use first 360 days as train; last 6 days have huge sentinel 9999 that must NOT leak
    data[-6:] = 9999.0
    train_idx = np.arange(len(dates) - 6)
    clim = SeasonalClimatology.fit(data, dates, train_idx, smooth_days=3)

    # Feb 29 (2008-02-29) -> slot 59
    assert doy_slot_366(dt.date(2008, 2, 29)) == 59
    fc = clim.forecast_for_dates([dt.date(2008, 2, 29)])
    assert fc.shape == (1, 6, 32, 36)
    # 3-day circular average around day index 59 (values 59, 60, 61) -> 60.0
    assert np.allclose(fc[0], 60.0, atol=1e-4)
    # Sentinel 9999 from excluded indices must never appear
    assert float(clim.table_366.max()) < 500.0


def test_split_isolation_and_no_gap_bridging() -> None:
    dates = pd.date_range("2017-12-20", "2018-01-15", freq="D")
    specs = parse_split_specs({
        "train": ["2017-12-20", "2017-12-31"],
        "val": ["2018-01-01", "2018-01-15"],
        "test": ["2020-01-01", "2020-12-31"],
    })
    idx = assign_split_indices(dates, specs)
    w_tr = build_consecutive_windows(dates, idx["train"], history_days=3, horizon_days=4)
    w_va = build_consecutive_windows(dates, idx["val"], history_days=3, horizon_days=4)
    assert_no_leakage({"train": w_tr, "val": w_va}, dates, history_days=3)


def test_hand_computed_physical_and_lat_weighted_rmse() -> None:
    pred = np.zeros((1, 6, 32, 36), dtype=np.float32)
    true = np.zeros((1, 6, 32, 36), dtype=np.float32)
    pred[0, 0] = 3.0  # constant error 3.0 on channel 0 -> unweighted & lat-weighted RMSE == 3.0
    true[0, 1] = 4.0  # constant error 4.0 on channel 1 -> RMSE == 4.0

    r = rmse_lat(pred, true)
    assert math.isclose(float(r[0]), 3.0, abs_tol=1e-5)
    assert math.isclose(float(r[1]), 4.0, abs_tol=1e-5)
    assert math.isclose(float(lat_weights().mean()), 1.0, abs_tol=1e-6)

    persist = np.zeros_like(true)
    persist[0, 0] = 6.0  # persist RMSE = 6.0 -> model SS = 1 - 3/6 = 0.5
    clim = np.zeros_like(true)
    clim[0, 0] = 6.0
    m = compute_physical_metrics(pred, true, persist, clim)
    assert math.isclose(m["skill_vs_best"]["t2m"], 0.5, abs_tol=1e-5)


def test_strict_rain_threshold_and_csi_zero_denominator() -> None:
    # Exactly 10.0 mm/day must NOT count as > 10.0
    pred = np.array([[10.0, 10.1], [0.0, 15.0]], dtype=np.float32)
    truth = np.array([[10.0, 12.0], [11.0, 5.0]], dtype=np.float32)
    # hits=1 (0,1), misses=1 (1,0), false_alarms=1 (1,1) -> CSI = 1/3
    assert math.isclose(csi(pred, truth), 1.0 / 3.0, abs_tol=1e-6)

    # Zero denominator -> NaN in csi(), and None after sanitize_for_json
    zeros = np.full((2, 2), 10.0, dtype=np.float32)
    assert math.isnan(csi(zeros, zeros))

    rc = compute_rain_contingency(zeros, zeros, zeros, zeros)
    assert rc["model"]["reason"] == "zero_events_in_pred_and_truth"
    sanitized = sanitize_for_json(rc)
    assert sanitized["model"]["csi"] is None
    assert sanitized["csi_skill_vs_best"] is None


def test_variance_ratio_constant_and_nonconstant() -> None:
    true_day = np.zeros((6, 32, 36), dtype=np.float32)
    true_day[0, :16, :] = 1.0
    true_day[0, 16:, :] = -1.0  # var = 1.0
    pred_day = true_day * 0.5   # var = 0.25 -> ratio = 0.25

    vr = variance_ratio(pred_day, true_day)
    assert math.isclose(float(vr[0]), 0.25, abs_tol=1e-5)
    assert math.isnan(float(vr[1]))  # constant truth -> NaN

    sm = compute_spatial_variance_metrics(pred_day[None, ...], true_day[None, ...])
    assert math.isclose(sm["mean_ratios"]["t2m"], 0.25, abs_tol=1e-5)


def test_deterministic_report_serialization_and_schema(tmp_path: Path) -> None:
    report = build_scientific_report(
        checkpoint_hash="abc123",
        dataset_split_hashes={"nc_sha256": "def456", "split_name": "val"},
        evaluation_code_ref="evaluation/benchmark.py@v4-a",
        per_lead_metrics={"day_1": {"rmse": float("nan")}},
        rain_contingency={"day_1": {"csi": float("inf")}},
        shock_diagnostics={"status": "not_run"},
        failed_windows=[],
        limitations=["Test limitation"],
    )
    out_file = tmp_path / "report.json"
    write_report_json(report, out_file)
    parsed = json.loads(out_file.read_text(encoding="utf-8"))
    assert parsed["per_lead_metrics"]["day_1"]["rmse"] is None
    assert parsed["rain_contingency"]["day_1"]["csi"] is None

    schema = json.loads((REPO_ROOT / "contracts" / "schemas" / "scientific_report.json").read_text(encoding="utf-8"))
    for key in schema["required"]:
        assert key in parsed


def test_multi_window_lat_weighted_rmse_aggregation() -> None:
    """Verify rmse_lat weights southern rows higher than northern rows and pools SE across windows."""
    w = lat_weights()
    assert w[0] > w[-1]  # 6.5 N has larger cos(lat) than 37.5 N

    # Window 0 has error 1.0 everywhere; Window 1 has error 3.0 everywhere -> pooled RMSE = sqrt((1 + 9)/2) = sqrt(5)
    pred = np.zeros((2, 6, 32, 36), dtype=np.float32)
    true = np.zeros((2, 6, 32, 36), dtype=np.float32)
    pred[0, 0] = 1.0
    pred[1, 0] = 3.0
    r = rmse_lat(pred, true)
    assert math.isclose(float(r[0]), math.sqrt(5.0), rel_tol=1e-5)

    # Error only at southernmost row vs northernmost row
    p_south = np.zeros((1, 6, 32, 36), dtype=np.float32)
    p_north = np.zeros((1, 6, 32, 36), dtype=np.float32)
    p_south[0, 0, 0, :] = 1.0
    p_north[0, 0, -1, :] = 1.0
    assert float(rmse_lat(p_south, true[:1])[0]) > float(rmse_lat(p_north, true[:1])[0])


def test_forecast_points_and_csi_skill_boundaries() -> None:
    """Verify saturation caps, negative-skill clamping, ref>=1 handling, and empty/NaN lists."""
    assert math.isnan(csi_skill(0.5, 1.0, 0.2))
    assert math.isnan(csi_skill(float("nan"), 0.2, 0.2))
    assert math.isclose(csi_skill(0.55, 0.5, 0.4), 0.10, abs_tol=1e-6)

    # Full saturation at SS_REF=0.12 and CSI_SS_REF=0.10
    fp_full = forecast_points([0.12, 0.25], [0.10, 0.30])
    assert math.isclose(fp_full["rmse_pts"], 30.0, abs_tol=1e-6)
    assert math.isclose(fp_full["csi_pts"], 15.0, abs_tol=1e-6)
    assert math.isclose(fp_full["points"], 45.0, abs_tol=1e-6)

    # Negative skill and empty/all-NaN lists yield 0.0 points
    fp_neg = forecast_points([-0.5], [-0.2])
    assert fp_neg["points"] == 0.0
    fp_empty = forecast_points([float("nan")], [])
    assert fp_empty["points"] == 0.0


def test_anti_blur_points_boundaries_and_inflation() -> None:
    """Verify 0.40 full credit, >2.50 zero credit, and NaN window handling."""
    ratios_ok = np.full((2, 6), 0.40, dtype=np.float32)
    assert math.isclose(anti_blur_points(ratios_ok), 10.0, abs_tol=1e-6)

    ratios_edge = np.full((1, 6), 2.50, dtype=np.float32)
    assert math.isclose(anti_blur_points(ratios_edge), 10.0, abs_tol=1e-6)

    # Inflating 3 of 6 channels above 2.5 zeroes out those 3 channels -> 5.0 points
    ratios_inflated = np.full((1, 6), 0.40, dtype=np.float32)
    ratios_inflated[0, :3] = 2.51
    assert math.isclose(anti_blur_points(ratios_inflated), 5.0, abs_tol=1e-6)

    # NaN in one window is ignored when another window is finite
    ratios_nan = np.array([[np.nan] * 6, [0.40] * 6], dtype=np.float32)
    assert math.isclose(anti_blur_points(ratios_nan), 10.0, abs_tol=1e-6)


def test_climatology_year_end_wraparound() -> None:
    """Verify circular smoothing across Dec 31 <-> Jan 1 boundary on the 366-slot ring."""
    dates = pd.date_range("2007-01-01", "2008-12-31", freq="D")
    data = np.zeros((len(dates), 6, 32, 36), dtype=np.float32)
    for i, d in enumerate(dates):
        if d.month == 1 and d.day == 1:
            data[i] = 10.0
        elif d.month == 12 and d.day == 31:
            data[i] = 20.0
    clim = SeasonalClimatology.fit(data, dates, np.arange(len(dates)), smooth_days=3)
    # Slot 0 (Jan 1) averages slots 365 (20.0), 0 (10.0), 1 (0.0) -> 10.0
    assert np.allclose(clim.table_366[0], 10.0, atol=1e-5)


def test_test_partition_is_sealed_by_default() -> None:
    """Verify run_benchmark blocks split_name='test' unless allow_test=True."""
    try:
        run_benchmark(
            nc_path=Path("nonexistent.nc"),
            artifact_dir=REPO_ROOT / "artifacts",
            splits_cfg={},
            split_name="test",
            allow_test=False,
        )
        assert False, "Expected PermissionError when test split is sealed"
    except PermissionError:
        pass


def test_smoke_report_matches_scientific_report_schema() -> None:
    """Validate generated v4_val_smoke.json (if present) against contracts/schemas/scientific_report.json."""
    smoke_path = REPO_ROOT / "reports" / "science" / "v4_val_smoke.json"
    if not smoke_path.is_file():
        return
    report = json.loads(smoke_path.read_text(encoding="utf-8"))
    schema = json.loads((REPO_ROOT / "contracts" / "schemas" / "scientific_report.json").read_text(encoding="utf-8"))
    for key in schema["required"]:
        assert key in report, f"Missing required schema key: {key}"
    assert isinstance(report["schema_version"], str)
    assert isinstance(report["checkpoint_hash"], str)
    assert isinstance(report["dataset_split_hashes"], dict)
    assert isinstance(report["evaluation_code_ref"], str)
    assert isinstance(report["per_lead_metrics"], dict)
    assert isinstance(report["rain_contingency"], dict)
    assert isinstance(report["shock_diagnostics"], dict)
    assert isinstance(report["ablations"], list)
    assert isinstance(report["limitations"], list)
    assert all(isinstance(x, str) for x in report["limitations"])


def test_benchmark_alignment_and_failed_window_accounting(tmp_path: Path) -> None:
    """Verify run_benchmark history/target alignment, day 1/4/8 indexing, and failed-window accounting."""
    import xarray as xr

    # Create a tiny synthetic NetCDF with 15 train days (2017) + 15 val days (2018)
    dates = pd.date_range("2017-12-17", "2018-01-15", freq="D")
    n_days = len(dates)
    data = np.zeros((n_days, 6, 32, 36), dtype=np.float32)
    data[:, 0] = 290.0
    data[:, 4] = 101000.0
    # Inject a NaN on day index 18 (2018-01-04) so any val window containing it fails engine input validation
    data[18, 0, 0, 0] = np.nan
    static = np.zeros((2, 32, 36), dtype=np.float32)

    nc_path = tmp_path / "synth.nc"
    ds = xr.Dataset(
        {"data": (["time", "channel", "lat", "lon"], data), "static": (["static_channel", "lat", "lon"], static)},
        coords={"time": dates, "channel": ["t2m", "tp", "u10", "v10", "msl", "tcwv"], "static_channel": ["land_sea_mask", "orography_m"], "lat": np.arange(6.5, 38.0), "lon": np.arange(65.5, 101.0)},
    )
    ds.to_netcdf(nc_path)

    splits_cfg = {
        "train": ["2017-12-17", "2017-12-31"],
        "val": ["2018-01-01", "2018-01-15"],
        "test": ["2020-01-01", "2021-12-31"],
    }
    rep = run_benchmark(nc_path, REPO_ROOT / "artifacts", splits_cfg, split_name="val", leads=(1, 4, 8), allow_test=False)
    # Val has 15 days -> 5 windows of length 11 (3+8); windows starting at idx 16, 17, 18 have NaN in history!
    assert rep["dataset_split_hashes"]["window_count_total"] == 5
    assert rep["dataset_split_hashes"]["window_count_failed"] == 3
    assert rep["dataset_split_hashes"]["window_count_succeeded"] == 2
    assert len(rep["failed_windows"]) == 3
    assert set(rep["per_lead_metrics"].keys()) == {"day_1", "day_4", "day_8"}
