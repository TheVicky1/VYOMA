"""Physical RMSE, skill, heavy-rain contingency, and spatial variance metrics."""

from __future__ import annotations

from typing import Any

import numpy as np

from evaluation.official_ref import (
    BLUR_MAX_RATIO,
    BLUR_MIN_RATIO,
    CHANNELS,
    RAIN_THRESH,
    anti_blur_points,
    csi_skill,
    skill_vs_best_ref,
    variance_ratio,
)


def compute_physical_metrics(
    pred: np.ndarray,
    truth: np.ndarray,
    persist: np.ndarray,
    clim: np.ndarray,
) -> dict[str, Any]:
    """Compute unweighted & latitude-weighted RMSE and skill per channel for [..., 6, 32, 36]."""
    unweighted_rmse = np.sqrt(np.mean((pred - truth) ** 2, axis=(-2, -1)).reshape(-1, 6).mean(axis=0))
    official = skill_vs_best_ref(pred, truth, persist, clim)
    return {
        "unweighted_rmse": {ch: float(unweighted_rmse[i]) for i, ch in enumerate(CHANNELS)},
        "lat_weighted_rmse": {ch: float(official["rmse"][i]) for i, ch in enumerate(CHANNELS)},
        "skill_vs_best": {ch: float(official["ss"][i]) for i, ch in enumerate(CHANNELS)},
        "skill_vs_persistence": {ch: float(official["ss_persist"][i]) for i, ch in enumerate(CHANNELS)},
        "skill_vs_climatology": {ch: float(official["ss_clim"][i]) for i, ch in enumerate(CHANNELS)},
    }


def compute_rain_contingency(
    pred_tp: np.ndarray,
    truth_tp: np.ndarray,
    persist_tp: np.ndarray,
    clim_tp: np.ndarray,
    threshold: float = RAIN_THRESH,
) -> dict[str, Any]:
    """Compute strict `tp > threshold` contingency counts, CSI, and official CSI skill."""
    def _counts_and_csi(p_arr: np.ndarray, t_arr: np.ndarray) -> dict[str, Any]:
        p = p_arr > threshold
        t = t_arr > threshold
        hits = int(np.sum(p & t))
        misses = int(np.sum((~p) & t))
        false_alarms = int(np.sum(p & (~t)))
        denom = hits + misses + false_alarms
        if denom == 0:
            return {"hits": hits, "misses": misses, "false_alarms": false_alarms, "csi": float("nan"), "reason": "zero_events_in_pred_and_truth"}
        return {"hits": hits, "misses": misses, "false_alarms": false_alarms, "csi": float(hits / denom), "reason": None}

    m = _counts_and_csi(pred_tp, truth_tp)
    p = _counts_and_csi(persist_tp, truth_tp)
    c = _counts_and_csi(clim_tp, truth_tp)
    skill = csi_skill(m["csi"], p["csi"], c["csi"])
    skill_reason = None if np.isfinite(skill) else "undefined_model_or_reference_csi"
    return {
        "threshold_mm_day": threshold,
        "model": m,
        "persistence": p,
        "climatology": c,
        "csi_skill_vs_best": skill,
        "csi_skill_reason": skill_reason,
    }


def compute_spatial_variance_metrics(
    preds_day: np.ndarray,
    truths_day: np.ndarray,
) -> dict[str, Any]:
    """Compute per-window [W, 6, 32, 36] spatial variance ratios and anti_blur_points."""
    ratios = np.stack([variance_ratio(preds_day[w], truths_day[w]) for w in range(len(preds_day))], axis=0)
    score = anti_blur_points(ratios)
    mean_ratios = {}
    for i, ch in enumerate(CHANNELS):
        col = ratios[:, i]
        finite = col[np.isfinite(col)]
        mean_ratios[ch] = float(finite.mean()) if len(finite) else float("nan")
    return {
        "per_window_ratios": [[float(x) for x in row] for row in ratios],
        "mean_ratios": mean_ratios,
        "anti_blur_points_out_of_10": float(score),
        "target_range": [BLUR_MIN_RATIO, BLUR_MAX_RATIO],
    }
