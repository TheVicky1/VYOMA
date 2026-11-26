"""Official V4-B shock causality evaluation for Bay, Arabian, and zero-shock controls."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from evaluation.data_loader import build_eval_windows, load_eval_dataset, phase_for_date
from evaluation.official_ref import (
    BOX_ARABIAN_SEA,
    BOX_BAY_OF_BENGAL,
    CHANNELS,
    STD_DEFAULT,
    anti_blur_points,
    causality_checks,
    causality_points,
    make_shock,
    null_consistent,
    validity,
    variance_ratio,
)
from evaluation.report import build_scientific_report
from inference.engine import load_engine
from inference.transforms import T2M_INDEX, T2M_MAX_K, T2M_MIN_K, TCWV_INDEX, TP_INDEX

SHOCK_STEPS = 10


def _strict_physical_validity(out: np.ndarray, steps: int) -> list[str]:
    """Combine official validity() with strict tp >= 0 and tcwv >= 0 product bounds."""
    issues = list(validity(out, steps))
    if np.isfinite(out).all() and out.shape == (steps, 6, 32, 36):
        if float(out[:, TP_INDEX].min()) < 0.0 and "negative rain" not in issues:
            issues.append("negative rain (< 0.0)")
        if float(out[:, TCWV_INDEX].min()) < 0.0:
            issues.append("negative tcwv (< 0.0)")
        t_min, t_max = float(out[:, T2M_INDEX].min()), float(out[:, T2M_INDEX].max())
        if t_min < T2M_MIN_K or t_max > T2M_MAX_K:
            if "t2m outside [-40, +60] C" not in issues:
                issues.append("t2m outside [233.15, 333.15] K")
    return issues


def _load_eval_std(stats_path: Path | None) -> tuple[np.ndarray, str]:
    if stats_path is not None and Path(stats_path).is_file():
        obj = json.loads(Path(stats_path).read_text(encoding="utf-8"))
        return np.asarray(obj["std"], dtype=np.float32), f"stats.json ({Path(stats_path).name})"
    return STD_DEFAULT.copy(), "STD_DEFAULT"


def _failure_reasons(res: dict[str, Any], valid_issues: list[str]) -> list[str]:
    reasons = list(valid_issues)
    for flag, label in (
        ("finite", "non_finite_difference"),
        ("nonzero", "below_nonzero_min_threshold"),
        ("localized", "day1_near_fraction_below_0.60"),
        ("propagates", "failed_outward_propagation_or_teleport"),
        ("stable", "exceeded_5_std_stability_bound"),
    ):
        if not res.get(flag, False):
            reasons.append(label)
    return reasons


def run_shock_benchmark(
    nc_path: Path,
    artifact_dir: Path,
    splits_cfg: dict[str, Any],
    stats_path: Path | None = None,
    split_name: str = "val",
    max_windows: int | None = None,
    window_stride: int = 1,
    allow_test: bool = False,
) -> dict[str, Any]:
    """Run official warm_ocean, monsoon_stall, and null shock evaluations on validation windows."""
    if split_name == "test" and not allow_test:
        raise PermissionError(
            "2020-2021 test partition is sealed; V4-B shock evaluation only runs on validation/train."
        )

    dataset = load_eval_dataset(nc_path, splits_cfg)
    engine = load_engine(artifact_dir, device="cpu")
    meta = engine.metadata()
    std, std_source = _load_eval_std(stats_path)

    history_days = int(meta["context_steps"])
    windows = build_eval_windows(dataset, split_name, history_days=history_days, horizon_days=SHOCK_STEPS)
    if window_stride > 1:
        windows = windows[::window_stride]
    if max_windows is not None and max_windows > 0:
        windows = windows[:max_windows]

    bay_results: list[dict[str, Any]] = []
    arabian_results: list[dict[str, Any]] = []
    null_results: list[dict[str, Any]] = []
    failed_windows: list[dict[str, Any]] = []

    bay_vr_day1: list[np.ndarray] = []
    bay_vr_day8: list[np.ndarray] = []
    arabian_vr_day1: list[np.ndarray] = []
    arabian_vr_day8: list[np.ndarray] = []

    for w_idx, (start_idx, end_idx) in enumerate(windows):
        hist = dataset.data_phys[start_idx : start_idx + history_days].copy()
        truth = dataset.data_phys[start_idx + history_days : end_idx + 1]
        phase = phase_for_date(dataset.dates[start_idx + history_days - 1])
        start_date_str = dataset.dates[start_idx].strftime("%Y-%m-%d")

        delta_bay = make_shock("warm_ocean", hist[-1], std)
        delta_arabian = make_shock("monsoon_stall", hist[-1], std)
        delta_null = make_shock("null", hist[-1], std)

        try:
            base_out = engine.rollout(hist, phase, SHOCK_STEPS, delta_physical=None)
            bay_out = engine.rollout(hist, phase, SHOCK_STEPS, delta_physical=delta_bay)
            arabian_out = engine.rollout(hist, phase, SHOCK_STEPS, delta_physical=delta_arabian)
            null_out = engine.rollout(hist, phase, SHOCK_STEPS, delta_physical=delta_null)
        except Exception as exc:
            failed_windows.append({
                "window_index": w_idx,
                "start_date": start_date_str,
                "reason": f"{type(exc).__name__}: {exc}",
            })
            continue

        # Zero-shock control
        exact_eq = bool(np.array_equal(base_out, null_out))
        max_abs_null = float(np.max(np.abs(null_out - base_out)))
        max_z_null = float(np.max(np.abs(null_out - base_out) / std[None, :, None, None]))
        null_ok = null_consistent(base_out, null_out, std)
        null_results.append({
            "window_index": w_idx,
            "start_date": start_date_str,
            "exact_equal": exact_eq,
            "null_consistent": null_ok,
            "max_abs_diff": max_abs_null,
            "max_z_diff": max_z_null,
        })

        # Bay & Arabian causality + validity + variance ratios
        for box, out, bucket, vr1, vr8 in (
            (BOX_BAY_OF_BENGAL, bay_out, bay_results, bay_vr_day1, bay_vr_day8),
            (BOX_ARABIAN_SEA, arabian_out, arabian_results, arabian_vr_day1, arabian_vr_day8),
        ):
            res = causality_checks(base_out, out, box, std)
            v_issues = _strict_physical_validity(out, SHOCK_STEPS)
            reasons = _failure_reasons(res, v_issues)
            vr1.append(variance_ratio(out[0], truth[0]))
            vr8.append(variance_ratio(out[7], truth[7]))
            bucket.append({
                "window_index": w_idx,
                "start_date": start_date_str,
                **res,
                "physical_valid": len(v_issues) == 0,
                "validity_issues": v_issues,
                "passed_all": len(reasons) == 0,
                "failure_reasons": reasons,
            })

    if not bay_results:
        raise RuntimeError(f"All {len(windows)} shock evaluation windows failed")

    def _summarize_shock(name: str, items: list[dict[str, Any]], vr1: list[np.ndarray], vr8: list[np.ndarray]) -> dict[str, Any]:
        n = len(items)
        vr1_arr = np.stack(vr1, axis=0)
        vr8_arr = np.stack(vr8, axis=0)
        return {
            "shock_name": name,
            "windows_evaluated": n,
            "pass_counts": {
                "nonzero": sum(int(x["nonzero"]) for x in items),
                "localized": sum(int(x["localized"]) for x in items),
                "propagates": sum(int(x["propagates"]) for x in items),
                "no_teleport": sum(int(x.get("no_teleport", False)) for x in items),
                "stable": sum(int(x["stable"]) for x in items),
                "physical_valid": sum(int(x["physical_valid"]) for x in items),
                "passed_all": sum(int(x["passed_all"]) for x in items),
            },
            "means": {
                "near_frac_day1": float(np.mean([x.get("near_frac_day1", np.nan) for x in items])),
                "out_energy_day1": float(np.mean([x.get("out_energy_day1", np.nan) for x in items])),
                "out_energy_days_4_8": float(np.mean([x.get("out_energy_days_4_8", np.nan) for x in items])),
                "far_frac_max": float(np.mean([x.get("far_frac_max", np.nan) for x in items])),
                "max_z": float(np.mean([x.get("max_z", np.nan) for x in items])),
            },
            "max_z_overall": float(np.max([x.get("max_z", 0.0) for x in items])),
            "day1_variance_ratio_mean": {ch: float(np.nanmean(vr1_arr[:, i])) for i, ch in enumerate(CHANNELS)},
            "day8_variance_ratio_mean": {ch: float(np.nanmean(vr8_arr[:, i])) for i, ch in enumerate(CHANNELS)},
            "day8_anti_blur_points": anti_blur_points(vr8_arr),
            "sample_failures": [x for x in items if not x["passed_all"]][:5],
        }

    # Official causality_points across evaluated windows
    pts_per_window = [
        causality_points([bay_results[i], arabian_results[i]], null_results[i]["null_consistent"])
        for i in range(len(bay_results))
    ]

    split_hash = hashlib.sha256(
        ",".join(d.strftime("%Y-%m-%d") for d in dataset.dates[dataset.split_indices[split_name]]).encode("utf-8")
    ).hexdigest()

    shock_diagnostics = {
        "std_source": std_source,
        "std_values": [float(x) for x in std],
        "warm_ocean_bay": _summarize_shock("warm_ocean", bay_results, bay_vr_day1, bay_vr_day8),
        "monsoon_stall_arabian": _summarize_shock("monsoon_stall", arabian_results, arabian_vr_day1, arabian_vr_day8),
        "zero_shock_control": {
            "windows_evaluated": len(null_results),
            "exact_equal_count": sum(int(x["exact_equal"]) for x in null_results),
            "null_consistent_count": sum(int(x["null_consistent"]) for x in null_results),
            "max_abs_diff_overall": float(np.max([x["max_abs_diff"] for x in null_results])),
            "max_z_diff_overall": float(np.max([x["max_z_diff"] for x in null_results])),
        },
        "mean_causality_points_out_of_15": float(np.mean(pts_per_window)),
    }

    return build_scientific_report(
        checkpoint_hash=meta["checkpoint_sha256"],
        dataset_split_hashes={
            "nc_sha256": dataset.nc_sha256,
            "split_name": split_name,
            "split_dates_sha256": split_hash,
            "window_count_total": len(windows),
            "window_count_succeeded": len(bay_results),
            "window_count_failed": len(failed_windows),
        },
        evaluation_code_ref="evaluation/shocks.py@v4-b (kit@689c8798bbff7f318a1e74878a6985abc646080a)",
        per_lead_metrics={"note": "See v4_val_benchmark.json for forecast skill metrics; this report focuses on V4-B shock causality."},
        rain_contingency={"note": "See v4_val_benchmark.json for heavy-rain CSI."},
        shock_diagnostics=shock_diagnostics,
        failed_windows=failed_windows,
        limitations=[
            f"Shock causality evaluated on {split_name!r} partition only; 2020-2021 test partition remains sealed.",
            "Interventions measure model-conditioned counterfactual sensitivity, not proven real-world atmospheric causation.",
        ],
    )

