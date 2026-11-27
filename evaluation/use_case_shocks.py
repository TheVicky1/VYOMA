"""Counterfactual initial-condition sensitivity diagnostics for the 5 real-world use cases.

Isolated from ``evaluation/shocks.py`` so the official V4-B benchmark and its
metrics remain untouched. ``ClimateEngine.rollout()`` applies ``delta_physical``
once to ``history[-1]``; these are counterfactual initial-condition sensitivity
experiments, not continuously forced cyclone simulations or validated real-world
cyclone forecasts.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from contracts.engine import LATITUDES, LONGITUDES, ClimateEngine
from evaluation.data_loader import build_eval_windows, load_eval_dataset, phase_for_date
from inference.transforms import (
    T2M_INDEX,
    T2M_MAX_K,
    T2M_MIN_K,
    TCWV_INDEX,
    TP_INDEX,
)

U10_INDEX = 2
V10_INDEX = 3
MSL_INDEX = 4

LATS_ARR = np.asarray(LATITUDES, dtype=np.float64)
LONS_ARR = np.asarray(LONGITUDES, dtype=np.float64)


def build_box_mask(
    lat_min: float,
    lat_max: float,
    lon_min: float,
    lon_max: float,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Build a reproducible [32, 36] boolean mask and explicit coordinate metadata."""
    lat_idx = np.where((LATS_ARR >= lat_min) & (LATS_ARR <= lat_max))[0]
    lon_idx = np.where((LONS_ARR >= lon_min) & (LONS_ARR <= lon_max))[0]
    if lat_idx.size == 0 or lon_idx.size == 0:
        raise ValueError(f"Empty grid box for lat=[{lat_min}, {lat_max}], lon=[{lon_min}, {lon_max}]")
    mask = np.zeros((len(LATITUDES), len(LONGITUDES)), dtype=bool)
    mask[np.ix_(lat_idx, lon_idx)] = True
    meta = {
        "lat_bounds_deg_n": [float(lat_min), float(lat_max)],
        "lon_bounds_deg_e": [float(lon_min), float(lon_max)],
        "grid_lat_centres_deg_n": [float(LATS_ARR[lat_idx[0]]), float(LATS_ARR[lat_idx[-1]])],
        "grid_lon_centres_deg_e": [float(LONS_ARR[lon_idx[0]]), float(LONS_ARR[lon_idx[-1]])],
        "row_indices_inclusive": [int(lat_idx[0]), int(lat_idx[-1])],
        "col_indices_inclusive": [int(lon_idx[0]), int(lon_idx[-1])],
        "cell_count": int(mask.sum()),
    }
    return mask, meta


def frozen_measurement_masks() -> dict[str, tuple[np.ndarray, dict[str, Any]]]:
    """Return frozen [32, 36] measurement masks for all target regions."""
    return {
        "central_india": build_box_mask(21.0, 24.0, 78.0, 81.0),
        "western_ghats_mumbai": build_box_mask(15.0, 21.0, 72.0, 75.0),
        "bay_coastal_impact": build_box_mask(12.0, 22.0, 80.0, 88.0),
        "tamil_nadu_wind_corridor": build_box_mask(8.0, 13.0, 76.0, 80.0),
        "gujarat_wind_corridor": build_box_mask(20.0, 24.0, 68.0, 73.0),
    }


def build_intervention_deltas(
    last_day_history: np.ndarray,
) -> tuple[dict[str, np.ndarray], dict[str, dict[str, Any]]]:
    """Construct the 4 core counterfactual perturbations + masks for ``history[-1]``."""
    if last_day_history.shape != (6, 32, 36):
        raise ValueError(f"Expected last_day_history shape (6, 32, 36), got {last_day_history.shape}")

    deltas: dict[str, np.ndarray] = {}
    masks_meta: dict[str, dict[str, Any]] = {}

    # 1. Bay marine heatwave: +3 K t2m, +15% TCWV over 8..20N, 82..94E
    bay_hw_mask, bay_hw_meta = build_box_mask(8.0, 20.0, 82.0, 94.0)
    d_bay_hw = np.zeros((6, 32, 36), dtype=np.float32)
    d_bay_hw[T2M_INDEX, bay_hw_mask] = 3.0
    d_bay_hw[TCWV_INDEX, bay_hw_mask] = 0.15 * last_day_history[TCWV_INDEX, bay_hw_mask]
    deltas["bay_marine_heatwave"] = d_bay_hw
    masks_meta["bay_marine_heatwave"] = {**bay_hw_meta, "forcing": "+3.0 K t2m, +15% tcwv"}

    # 2. Arabian pressure anomaly: -400 Pa MSL over 10..20N, 65..74E
    arab_p_mask, arab_p_meta = build_box_mask(10.0, 20.0, 65.0, 74.0)
    d_arab_p = np.zeros((6, 32, 36), dtype=np.float32)
    d_arab_p[MSL_INDEX, arab_p_mask] = -400.0
    deltas["arabian_pressure_anomaly"] = d_arab_p
    masks_meta["arabian_pressure_anomaly"] = {**arab_p_meta, "forcing": "-400 Pa (-4 hPa) msl"}

    # 3. Bay pressure anomaly: -600 Pa MSL over 12..20N, 82..90E
    bay_p_mask, bay_p_meta = build_box_mask(12.0, 20.0, 82.0, 90.0)
    d_bay_p = np.zeros((6, 32, 36), dtype=np.float32)
    d_bay_p[MSL_INDEX, bay_p_mask] = -600.0
    deltas["bay_pressure_anomaly"] = d_bay_p
    masks_meta["bay_pressure_anomaly"] = {**bay_p_meta, "forcing": "-600 Pa (-6 hPa) msl"}

    # 4. Arabian wind stall: -40% u10/v10 over 8..20N, 65..75E
    arab_w_mask, arab_w_meta = build_box_mask(8.0, 20.0, 65.0, 75.0)
    d_arab_w = np.zeros((6, 32, 36), dtype=np.float32)
    d_arab_w[U10_INDEX, arab_w_mask] = -0.4 * last_day_history[U10_INDEX, arab_w_mask]
    d_arab_w[V10_INDEX, arab_w_mask] = -0.4 * last_day_history[V10_INDEX, arab_w_mask]
    deltas["arabian_wind_stall"] = d_arab_w
    masks_meta["arabian_wind_stall"] = {**arab_w_meta, "forcing": "-40% u10, -40% v10"}

    return deltas, masks_meta


def check_rollout_stability(out: np.ndarray, steps: int) -> dict[str, Any]:
    """Verify finite outputs and documented physical bounds without arbitrary wind/MSL caps."""
    shape_ok = out.shape == (steps, 6, 32, 36)
    finite_all = bool(np.isfinite(out).all())
    tp_min = float(np.nanmin(out[:, TP_INDEX])) if finite_all else None
    tcwv_min = float(np.nanmin(out[:, TCWV_INDEX])) if finite_all else None
    t2m_min = float(np.nanmin(out[:, T2M_INDEX])) if finite_all else None
    t2m_max = float(np.nanmax(out[:, T2M_INDEX])) if finite_all else None
    msl_finite = bool(np.isfinite(out[:, MSL_INDEX]).all())
    wind_finite = bool(np.isfinite(out[:, U10_INDEX]).all() and np.isfinite(out[:, V10_INDEX]).all())

    passed = bool(
        shape_ok
        and finite_all
        and msl_finite
        and wind_finite
        and (tp_min is not None and tp_min >= 0.0)
        and (tcwv_min is not None and tcwv_min >= 0.0)
        and (t2m_min is not None and t2m_min >= T2M_MIN_K)
        and (t2m_max is not None and t2m_max <= T2M_MAX_K)
    )
    return {
        "steps": int(steps),
        "passed": passed,
        "shape_ok": shape_ok,
        "finite_all": finite_all,
        "msl_finite": msl_finite,
        "wind_finite": wind_finite,
        "tp_min_mm_day": tp_min,
        "tcwv_min_kg_m2": tcwv_min,
        "t2m_min_k": t2m_min,
        "t2m_max_k": t2m_max,
    }


def sanitize_json(obj: Any, nonfinite_notes: list[str], path: str = "root") -> Any:
    """Convert any non-finite float to None and record the path."""
    if isinstance(obj, dict):
        return {k: sanitize_json(v, nonfinite_notes, f"{path}.{k}") for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_json(v, nonfinite_notes, f"{path}[{i}]") for i, v in enumerate(obj)]
    if isinstance(obj, (float, np.floating)):
        val = float(obj)
        if not math.isfinite(val):
            nonfinite_notes.append(f"{path}: non-finite value converted to null")
            return None
        return val
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    return obj


def _measure_case_pair(
    base_14: np.ndarray,
    pert_14: np.ndarray,
    masks: dict[str, tuple[np.ndarray, dict[str, Any]]],
) -> dict[str, dict[str, Any]]:
    """Compute domain metrics for 10-day and 14-day windows from 14-step rollouts."""
    m_ci = masks["central_india"][0]
    m_wg = masks["western_ghats_mumbai"][0]
    m_bc = masks["bay_coastal_impact"][0]
    m_tn = masks["tamil_nadu_wind_corridor"][0]
    m_gj = masks["gujarat_wind_corridor"][0]

    base_ws = np.sqrt(base_14[:, U10_INDEX] ** 2 + base_14[:, V10_INDEX] ** 2)
    pert_ws = np.sqrt(pert_14[:, U10_INDEX] ** 2 + pert_14[:, V10_INDEX] ** 2)

    # Cumulative 14d rainfall per cell
    base_cum14 = base_14[:, TP_INDEX].sum(axis=0)
    pert_cum14 = pert_14[:, TP_INDEX].sum(axis=0)

    base_wg_reg_days = int((base_14[:, TP_INDEX, m_wg].mean(axis=1) > 10.0).sum())
    pert_wg_reg_days = int((pert_14[:, TP_INDEX, m_wg].mean(axis=1) > 10.0).sum())
    base_wg_cell_days = int((base_14[:, TP_INDEX, m_wg] > 10.0).sum())
    pert_wg_cell_days = int((pert_14[:, TP_INDEX, m_wg] > 10.0).sum())

    return {
        "central_india_10d": {
            "tp_mean_delta_mm_day": float((pert_14[:10, TP_INDEX, m_ci] - base_14[:10, TP_INDEX, m_ci]).mean()),
            "tp_cum_delta_mm": float(
                pert_14[:10, TP_INDEX, m_ci].sum(axis=0).mean() - base_14[:10, TP_INDEX, m_ci].sum(axis=0).mean()
            ),
            "tcwv_mean_delta_kg_m2": float((pert_14[:10, TCWV_INDEX, m_ci] - base_14[:10, TCWV_INDEX, m_ci]).mean()),
        },
        "central_india_14d": {
            "tp_mean_delta_mm_day": float((pert_14[:, TP_INDEX, m_ci] - base_14[:, TP_INDEX, m_ci]).mean()),
            "tp_cum_delta_mm": float(pert_cum14[m_ci].mean() - base_cum14[m_ci].mean()),
            "tcwv_mean_delta_kg_m2": float((pert_14[:, TCWV_INDEX, m_ci] - base_14[:, TCWV_INDEX, m_ci]).mean()),
        },
        "western_ghats_mumbai_14d": {
            "tp_cum_delta_mm": float(pert_cum14[m_wg].mean() - base_cum14[m_wg].mean()),
            "regional_mean_heavy_rain_days_base": base_wg_reg_days,
            "regional_mean_heavy_rain_days_pert": pert_wg_reg_days,
            "regional_mean_heavy_rain_days_shift": int(pert_wg_reg_days - base_wg_reg_days),
            "grid_cell_heavy_rain_exceedances_base": base_wg_cell_days,
            "grid_cell_heavy_rain_exceedances_pert": pert_wg_cell_days,
            "grid_cell_heavy_rain_exceedances_shift": int(pert_wg_cell_days - base_wg_cell_days),
            "heavy_rain_day_definitions": {
                "regional_mean": "Days in 14-day window where spatial-mean tp across Western Ghats mask > 10.0 mm/day",
                "grid_cell_exceedances": (
                    "Total (day, grid_cell) pairs in 14-day window within Western Ghats mask where cell tp > 10.0 mm/day"
                ),
            },
        },
        "bay_coastal_14d": {
            "extreme_cells_gt100mm_base": int((base_cum14[m_bc] > 100.0).sum()),
            "extreme_cells_gt100mm_pert": int((pert_cum14[m_bc] > 100.0).sum()),
            "extreme_cells_gt100mm_shift": int((pert_cum14[m_bc] > 100.0).sum() - (base_cum14[m_bc] > 100.0).sum()),
            "peak_cell_cum_delta_mm": float((pert_cum14[m_bc] - base_cum14[m_bc]).max()),
        },
        "wind_corridors_14d": {
            "tamil_nadu_wind_speed_delta_m_s": float((pert_ws[:, m_tn] - base_ws[:, m_tn]).mean()),
            "tamil_nadu_wind_speed_min_delta_m_s": float((pert_ws[:, m_tn] - base_ws[:, m_tn]).min()),
            "gujarat_wind_speed_delta_m_s": float((pert_ws[:, m_gj] - base_ws[:, m_gj]).mean()),
            "gujarat_wind_speed_min_delta_m_s": float((pert_ws[:, m_gj] - base_ws[:, m_gj]).min()),
        },
    }


def evaluate_use_case_shocks(
    engine: ClimateEngine,
    demo_path: Path,
    nc_path: Path | None = None,
    splits_cfg: dict[str, Any] | None = None,
    window_stride: int = 10,
) -> dict[str, Any]:
    """Run all 4 counterfactual sensitivity experiments on demo input and held-out val windows."""
    nonfinite_notes: list[str] = []
    masks = frozen_measurement_masks()
    measurement_masks_meta = {k: meta for k, (_, meta) in masks.items()}

    demo = json.loads(demo_path.read_text(encoding="utf-8"))
    demo_hist = np.asarray(demo["init_states"], dtype=np.float32)
    demo_phase = [float(demo["doy_sincos"][0]), float(demo["doy_sincos"][1])]

    demo_base_14 = engine.rollout(demo_hist, demo_phase, 14, None)
    demo_zero_14 = engine.rollout(demo_hist, demo_phase, 14, np.zeros((6, 32, 36), dtype=np.float32))
    null_exact = bool(np.array_equal(demo_base_14, demo_zero_14))

    deltas, intervention_masks_meta = build_intervention_deltas(demo_hist[-1])
    demo_results: dict[str, Any] = {}
    stability_records: dict[str, Any] = {"baseline_14d": check_rollout_stability(demo_base_14, 14)}

    for name, delta in deltas.items():
        pert_14 = engine.rollout(demo_hist, demo_phase, 14, delta)
        stability_records[f"{name}_14d"] = check_rollout_stability(pert_14, 14)
        metrics = _measure_case_pair(demo_base_14, pert_14, masks)
        demo_results[name] = {
            "bay_marine_heatwave": {
                "central_india_10d": metrics["central_india_10d"],
                "central_india_14d": metrics["central_india_14d"],
            },
            "arabian_pressure_anomaly": {"western_ghats_mumbai_14d": metrics["western_ghats_mumbai_14d"]},
            "bay_pressure_anomaly": {"bay_coastal_14d": metrics["bay_coastal_14d"]},
            "arabian_wind_stall": {"wind_corridors_14d": metrics["wind_corridors_14d"]},
        }[name]

    val_summary: dict[str, Any] | None = None
    if nc_path is not None and nc_path.is_file() and splits_cfg is not None:
        dataset = load_eval_dataset(nc_path, splits_cfg)
        all_windows = build_eval_windows(dataset, "val", history_days=3, horizon_days=14)
        windows = all_windows[::window_stride]
        agg: dict[str, list[dict[str, float]]] = {k: [] for k in deltas}
        val_all_stable = True
        for start_idx, _ in windows:
            hist = dataset.data_phys[start_idx : start_idx + 3].astype(np.float32)
            phase = phase_for_date(dataset.dates[start_idx + 2])
            b14 = engine.rollout(hist, phase, 14, None)
            if not check_rollout_stability(b14, 14)["passed"]:
                val_all_stable = False
            w_deltas, _ = build_intervention_deltas(hist[-1])
            for name, delta in w_deltas.items():
                p14 = engine.rollout(hist, phase, 14, delta)
                if not check_rollout_stability(p14, 14)["passed"]:
                    val_all_stable = False
                m = _measure_case_pair(b14, p14, masks)
                if name == "bay_marine_heatwave":
                    agg[name].append({
                        "ci_10d_tp_delta": m["central_india_10d"]["tp_mean_delta_mm_day"],
                        "ci_14d_tp_delta": m["central_india_14d"]["tp_mean_delta_mm_day"],
                        "ci_14d_tcwv_delta": m["central_india_14d"]["tcwv_mean_delta_kg_m2"],
                    })
                elif name == "arabian_pressure_anomaly":
                    wg = m["western_ghats_mumbai_14d"]
                    agg[name].append({
                        "wg_14d_tp_cum_delta": wg["tp_cum_delta_mm"],
                        "wg_14d_regional_mean_heavy_days_shift": float(wg["regional_mean_heavy_rain_days_shift"]),
                        "wg_14d_grid_cell_heavy_exceedances_shift": float(wg["grid_cell_heavy_rain_exceedances_shift"]),
                    })
                elif name == "bay_pressure_anomaly":
                    agg[name].append({
                        "bay_14d_extreme_cells_shift": float(m["bay_coastal_14d"]["extreme_cells_gt100mm_shift"]),
                        "bay_14d_peak_cell_delta_mm": m["bay_coastal_14d"]["peak_cell_cum_delta_mm"],
                    })
                elif name == "arabian_wind_stall":
                    agg[name].append({
                        "tn_14d_wind_delta_m_s": m["wind_corridors_14d"]["tamil_nadu_wind_speed_delta_m_s"],
                        "gj_14d_wind_delta_m_s": m["wind_corridors_14d"]["gujarat_wind_speed_delta_m_s"],
                    })

        val_summary = {
            "split": "val",
            "analysis_scope": "sampled_validation_subset",
            "windows_evaluated": len(windows),
            "total_available_val_windows": len(all_windows),
            "window_stride": int(window_stride),
            "sampling_note": (
                f"Sampled validation analysis evaluating {len(windows)} strided windows "
                f"(window_stride={int(window_stride)}) out of {len(all_windows)} available val windows; "
                "exploratory sensitivity evidence, not an exhaustive full-validation-split qualification."
            ),
            "sealed_test_untouched": True,
            "all_14d_rollouts_physically_stable": val_all_stable,
            "means": {
                name: {k: float(np.mean([r[k] for r in rows])) for k in rows[0]}
                for name, rows in agg.items()
                if rows
            },
        }

    payload = {
        "scope": (
            "Counterfactual initial-condition sensitivity experiments (delta_physical applied once to history[-1]); "
            "not continuously forced cyclone simulations or validated real-world cyclone forecasts."
        ),
        "checkpoint_hash": engine.metadata()["model_hash"],
        "null_equivalence": {"delta_none_equals_zero_tensor_14d": null_exact},
        "intervention_masks": intervention_masks_meta,
        "measurement_masks": measurement_masks_meta,
        "demo_sample_14d": {
            "source": str(demo_path.name),
            "dates": demo.get("provenance", {}).get("dates"),
            "results": demo_results,
            "stability": stability_records,
        },
        "val_summary": val_summary,
        "nonfinite_notes": nonfinite_notes,
    }
    return sanitize_json(payload, nonfinite_notes)
