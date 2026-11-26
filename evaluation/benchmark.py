"""Evaluation orchestration over chronological splits using the real ClimateEngine."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np

from evaluation.baselines import SeasonalClimatology, persistence_rollout
from evaluation.data_loader import build_eval_windows, load_eval_dataset, phase_for_date
from evaluation.metrics import (
    compute_physical_metrics,
    compute_rain_contingency,
    compute_spatial_variance_metrics,
)
from evaluation.official_ref import forecast_points
from evaluation.report import build_scientific_report
from inference.engine import load_engine

REQUIRED_LEADS = (1, 4, 8)
DIAGNOSTIC_LEADS = (1, 2, 4, 8, 10, 14)


def run_benchmark(
    nc_path: Path,
    artifact_dir: Path,
    splits_cfg: dict[str, Any],
    split_name: str = "val",
    leads: tuple[int, ...] = (1, 4, 8, 10),
    max_windows: int | None = None,
    allow_test: bool = False,
) -> dict[str, Any]:
    """Evaluate ClimateEngine, Persistence, and Train Climatology on a chronological split.

    By default, `split_name == "test"` is blocked (`allow_test=False`) so the
    2020-2021 test partition stays sealed during V4-A development.
    """
    if split_name == "test" and not allow_test:
        raise PermissionError(
            "2020-2021 test partition is sealed during V4-A development; pass allow_test=True only for final evaluation."
        )

    dataset = load_eval_dataset(nc_path, splits_cfg)
    engine = load_engine(artifact_dir, device="cpu")
    meta = engine.metadata()

    history_days = int(meta["context_steps"])
    horizon = max(leads)

    # Fit 366-slot seasonal climatology strictly on 2005-2017 training indices
    clim_model = SeasonalClimatology.fit(dataset.data_phys, dataset.dates, dataset.split_indices["train"])

    windows = build_eval_windows(dataset, split_name, history_days=history_days, horizon_days=horizon)
    if max_windows is not None and max_windows > 0:
        windows = windows[:max_windows]

    preds_all: list[np.ndarray] = []
    truths_all: list[np.ndarray] = []
    pers_all: list[np.ndarray] = []
    clim_all: list[np.ndarray] = []
    failed_windows: list[dict[str, Any]] = []

    for w_idx, (start_idx, end_idx) in enumerate(windows):
        hist = dataset.data_phys[start_idx : start_idx + history_days]
        truth = dataset.data_phys[start_idx + history_days : end_idx + 1]
        target_dates = dataset.dates[start_idx + history_days : end_idx + 1]
        phase = phase_for_date(dataset.dates[start_idx + history_days - 1])

        try:
            pred = engine.rollout(hist, phase, horizon, delta_physical=None)
        except Exception as exc:
            failed_windows.append({
                "window_index": w_idx,
                "start_date": dataset.dates[start_idx].strftime("%Y-%m-%d"),
                "reason": f"{type(exc).__name__}: {exc}",
            })
            continue

        preds_all.append(pred)
        truths_all.append(truth)
        pers_all.append(persistence_rollout(hist, horizon))
        clim_all.append(clim_model.forecast_for_dates(target_dates))

    if not preds_all:
        raise RuntimeError(f"All {len(windows)} windows failed in split {split_name!r}")

    preds_arr = np.stack(preds_all, axis=0)   # [W, H, 6, 32, 36]
    truths_arr = np.stack(truths_all, axis=0)
    pers_arr = np.stack(pers_all, axis=0)
    clim_arr = np.stack(clim_all, axis=0)

    per_lead_metrics: dict[str, Any] = {}
    rain_contingency: dict[str, Any] = {}
    ss_day4_list: list[float] = []
    csi_ss_day4_list: list[float] = []

    for lead in leads:
        k = lead - 1
        p_k = preds_arr[:, k]
        t_k = truths_arr[:, k]
        pe_k = pers_arr[:, k]
        cl_k = clim_arr[:, k]

        phys_m = compute_physical_metrics(p_k, t_k, pe_k, cl_k)
        var_m = compute_spatial_variance_metrics(p_k, t_k)
        rain_m = compute_rain_contingency(p_k[:, 1], t_k[:, 1], pe_k[:, 1], cl_k[:, 1])

        per_lead_metrics[f"day_{lead}"] = {
            **phys_m,
            "spatial_variance": var_m,
        }
        rain_contingency[f"day_{lead}"] = rain_m

        if lead in REQUIRED_LEADS:
            # Collect per-window mean channel skill & CSI skill for official forecast_points diagnostic
            for w in range(len(preds_arr)):
                wm = compute_physical_metrics(p_k[w : w + 1], t_k[w : w + 1], pe_k[w : w + 1], cl_k[w : w + 1])
                vals = [v for v in wm["skill_vs_best"].values() if np.isfinite(v)]
                if vals:
                    ss_day4_list.append(float(np.mean(vals)))
                wr = compute_rain_contingency(p_k[w, 1], t_k[w, 1], pe_k[w, 1], cl_k[w, 1])
                if np.isfinite(wr["csi_skill_vs_best"]):
                    csi_ss_day4_list.append(float(wr["csi_skill_vs_best"]))

    split_hash = hashlib.sha256(
        ",".join(d.strftime("%Y-%m-%d") for d in dataset.dates[dataset.split_indices[split_name]]).encode("utf-8")
    ).hexdigest()

    return build_scientific_report(
        checkpoint_hash=meta["checkpoint_sha256"],
        dataset_split_hashes={
            "nc_sha256": dataset.nc_sha256,
            "split_name": split_name,
            "split_dates_sha256": split_hash,
            "window_count_total": len(windows),
            "window_count_succeeded": len(preds_arr),
            "window_count_failed": len(failed_windows),
        },
        evaluation_code_ref="evaluation/benchmark.py@v4-a",
        per_lead_metrics=per_lead_metrics,
        rain_contingency=rain_contingency,
        shock_diagnostics={"status": "not_run_in_v4a", "note": "Shock causality suite scheduled for V4-B."},
        failed_windows=failed_windows,
        limitations=[
            f"Evaluated on {split_name!r} partition only; 2020-2021 test partition remains sealed.",
            "H1 checkpoint was trained up to horizon=4; longer-lead skill requires V4 candidate training.",
        ],
        extra={
            "official_forecast_points_diagnostic": forecast_points(ss_day4_list, csi_ss_day4_list),
        },
    )
