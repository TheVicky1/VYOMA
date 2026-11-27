"""Science regression tests for 14-day stability, pressure box shocks, and report integrity."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from evaluation.use_case_shocks import (
    build_intervention_deltas,
    check_rollout_stability,
    frozen_measurement_masks,
)
from inference.engine import load_engine

ROOT = Path(__file__).resolve().parents[2]


def _load_demo():
    demo = json.loads((ROOT / "demo_inputs" / "sample_initial_state.json").read_text(encoding="utf-8"))
    hist = np.asarray(demo["init_states"], dtype=np.float32)
    phase = [float(demo["doy_sincos"][0]), float(demo["doy_sincos"][1])]
    return hist, phase


def test_demo_14_day_rollout_stability_and_zero_shock_equivalence():
    engine = load_engine(ROOT / "artifacts", device="cpu")
    hist, phase = _load_demo()

    out_none_a = engine.rollout(hist, phase, 14, None)
    out_none_b = engine.rollout(hist, phase, 14, None)
    out_zero = engine.rollout(hist, phase, 14, np.zeros((6, 32, 36), dtype=np.float32))

    # Determinism & exact zero-shock equivalence
    np.testing.assert_array_equal(out_none_a, out_none_b)
    np.testing.assert_array_equal(out_none_a, out_zero)

    # Documented 14-day physical bounds (tp >= 0, tcwv >= 0, t2m in [233.15, 333.15] K, finite MSL/winds)
    stability = check_rollout_stability(out_none_a, 14)
    assert stability["passed"] is True, stability


def test_pressure_box_perturbations_14_day_deterministic_and_bounded():
    engine = load_engine(ROOT / "artifacts", device="cpu")
    hist, phase = _load_demo()
    base_14 = engine.rollout(hist, phase, 14, None)

    deltas, masks_meta = build_intervention_deltas(hist[-1])
    assert masks_meta["arabian_pressure_anomaly"]["lat_bounds_deg_n"] == [10.0, 20.0]
    assert masks_meta["arabian_pressure_anomaly"]["lon_bounds_deg_e"] == [65.0, 74.0]
    assert masks_meta["bay_pressure_anomaly"]["lat_bounds_deg_n"] == [12.0, 20.0]
    assert masks_meta["bay_pressure_anomaly"]["lon_bounds_deg_e"] == [82.0, 90.0]

    for key in ("arabian_pressure_anomaly", "bay_pressure_anomaly", "bay_marine_heatwave", "arabian_wind_stall"):
        delta = deltas[key]
        out_a = engine.rollout(hist, phase, 14, delta)
        out_b = engine.rollout(hist, phase, 14, delta)
        np.testing.assert_array_equal(out_a, out_b)
        assert np.any(out_a != base_14), f"{key} produced zero response"
        stability = check_rollout_stability(out_a, 14)
        assert stability["passed"] is True, (key, stability)


def test_frozen_measurement_masks_are_explicit_and_nonempty():
    masks = frozen_measurement_masks()
    expected_keys = {
        "central_india",
        "western_ghats_mumbai",
        "bay_coastal_impact",
        "tamil_nadu_wind_corridor",
        "gujarat_wind_corridor",
    }
    assert set(masks) == expected_keys
    for name, (arr, meta) in masks.items():
        assert arr.shape == (32, 36)
        assert int(arr.sum()) == meta["cell_count"] > 0, name


def test_c3a_shock_report_schema_and_use_case_evidence():
    from jsonschema import Draft202012Validator

    schema = json.loads((ROOT / "contracts" / "schemas" / "scientific_report.json").read_text(encoding="utf-8"))
    report_path = ROOT / "reports" / "science" / "c3a_shock_benchmark.json"
    report = json.loads(
        report_path.read_text(encoding="utf-8"),
        parse_constant=lambda val: (_ for _ in ()).throw(ValueError(f"Non-finite JSON constant: {val}")),
    )

    Draft202012Validator(schema).validate(report)
    diag = report["shock_diagnostics"]
    # Existing V4-B sections preserved
    assert "warm_ocean_bay" in diag
    assert "monsoon_stall_arabian" in diag
    assert "zero_shock_control" in diag
    assert diag["zero_shock_control"]["null_consistent_count"] == 718
    # New use-case interventions section present
    uc = diag["use_case_interventions"]
    assert uc["checkpoint_hash"] == report["checkpoint_hash"]
    assert uc["null_equivalence"]["delta_none_equals_zero_tensor_14d"] is True
    assert set(uc["demo_sample_14d"]["results"]) == {
        "bay_marine_heatwave",
        "arabian_pressure_anomaly",
        "bay_pressure_anomaly",
        "arabian_wind_stall",
    }
    wg = uc["demo_sample_14d"]["results"]["arabian_pressure_anomaly"]["western_ghats_mumbai_14d"]
    assert "regional_mean_heavy_rain_days_shift" in wg
    assert "grid_cell_heavy_rain_exceedances_shift" in wg
    assert "heavy_rain_day_definitions" in wg
    if uc.get("val_summary") is not None:
        assert uc["val_summary"]["analysis_scope"] == "sampled_validation_subset"

