"""Exact pinned scoring & contract helpers from OfficialAbhinavSingh/yug-monsoon-kit.

Source commit: 689c8798bbff7f318a1e74878a6985abc646080a (release v1.0.0)
Modules mirrored: monsoon_r1/contract.py and monsoon_r1/scoring.py.
"""

from __future__ import annotations

import numpy as np

CHANNELS = ("t2m", "tp", "u10", "v10", "msl", "tcwv")
NC, NLAT, NLON = 6, 32, 36
LAT = np.arange(6.5, 37.5 + 1e-9, 1.0)
LON = np.arange(65.5, 100.5 + 1e-9, 1.0)

BOX_BAY_OF_BENGAL = (8.0, 20.0, 82.0, 94.0)
BOX_ARABIAN_SEA = (8.0, 20.0, 65.0, 75.0)

SS_REF = 0.12
CSI_SS_REF = 0.10
RAIN_THRESH = 10.0
BLUR_MIN_RATIO = 0.40
BLUR_MAX_RATIO = 2.5
STD_DEFAULT = np.array([8.0, 8.0, 3.5, 2.5, 450.0, 20.0], "f4")
NULL_TOL = 1e-3
NONZERO_MIN = 1e-3
LOCAL_MIN_FRAC = 0.60
DILATE = 3
MAX_SPEED_CELLS_PER_DAY = 8.0
STABLE_MAX_STD = 5.0


def lat_weights() -> np.ndarray:
    """Cosine-latitude weights normalized to unit mean."""
    w = np.cos(np.deg2rad(LAT))
    return w / w.mean()


def box_mask(box: tuple[float, float, float, float]) -> np.ndarray:
    """Inclusive rectangular lat/lon mask on the 32x36 grid."""
    la0, la1, lo0, lo1 = box
    return ((LAT >= la0) & (LAT <= la1))[:, None] & ((LON >= lo0) & (LON <= lo1))[None, :]


def rmse_lat(pred: np.ndarray, true: np.ndarray) -> np.ndarray:
    """Latitude-weighted RMSE per channel for [..., 6, 32, 36] arrays."""
    w = lat_weights()[:, None]
    se = (pred - true) ** 2
    return np.sqrt((se * w).mean(axis=(-2, -1)).reshape(-1, NC).mean(axis=0))


def skill_vs_best_ref(pred: np.ndarray, true: np.ndarray, persist: np.ndarray, clim: np.ndarray) -> dict[str, np.ndarray]:
    """SS = 1 - RMSE / min(RMSE_persistence, RMSE_climatology), per channel."""
    r, rp, rc = rmse_lat(pred, true), rmse_lat(persist, true), rmse_lat(clim, true)
    best = np.minimum(rp, rc)
    with np.errstate(divide="ignore", invalid="ignore"):
        ss = np.where(best > 0, 1 - r / best, np.nan)
        sp = np.where(rp > 0, 1 - r / rp, np.nan)
        sc = np.where(rc > 0, 1 - r / rc, np.nan)
    return {"rmse": r, "ss": ss, "ss_persist": sp, "ss_clim": sc}


def csi(pred_tp: np.ndarray, true_tp: np.ndarray, thr: float = RAIN_THRESH) -> float:
    """Strict > thr Critical Success Index."""
    p, t = pred_tp > thr, true_tp > thr
    h = int((p & t).sum())
    m = int((~p & t).sum())
    f = int((p & ~t).sum())
    return float("nan") if h + m + f == 0 else h / (h + m + f)


def csi_skill(csi_model: float, csi_persist: float, csi_clim: float) -> float:
    """(CSI - ref) / (1 - ref) where ref = max(csi_persist, csi_clim)."""
    ref = np.nanmax([csi_persist, csi_clim]) if np.isfinite([csi_persist, csi_clim]).any() else float("nan")
    if not np.isfinite(csi_model) or not np.isfinite(ref) or ref >= 1:
        return float("nan")
    return float((csi_model - ref) / (1 - ref))


def forecast_points(ss_by_window: list[float], csi_ss_by_window: list[float]) -> dict[str, float]:
    """Official forecast_points saturation helper (30 RMSE + 15 CSI)."""
    ss = np.array([x for x in ss_by_window if np.isfinite(x)])
    cs = np.array([x for x in csi_ss_by_window if np.isfinite(x)])
    ss_m = float(ss.mean()) if len(ss) else float("nan")
    cs_m = float(cs.mean()) if len(cs) else float("nan")
    rmse_pts = 30.0 * float(np.clip(ss_m / SS_REF, 0, 1)) if np.isfinite(ss_m) else 0.0
    csi_pts = 15.0 * float(np.clip(cs_m / CSI_SS_REF, 0, 1)) if np.isfinite(cs_m) else 0.0
    return {"mean_ss": ss_m, "mean_csi_skill": cs_m, "rmse_pts": rmse_pts, "csi_pts": csi_pts, "points": rmse_pts + csi_pts}


def variance_ratio(pred_day: np.ndarray, true_day: np.ndarray) -> np.ndarray:
    """Spatial variance of predicted field / real field per channel ([6, 32, 36] each)."""
    vp = pred_day.reshape(NC, -1).var(axis=1)
    vt = true_day.reshape(NC, -1).var(axis=1)
    return np.where(vt > 0, vp / np.maximum(vt, 1e-30), np.nan)


def anti_blur_points(ratios: np.ndarray, max_pts: float = 10.0) -> float:
    """ratios [windows, 6]: full credit at >= 0.40 of real variance, 0 if > 2.5x."""
    ok_cnt = np.isfinite(ratios).sum(axis=0)
    r = np.where(ok_cnt > 0, np.nansum(np.where(np.isfinite(ratios), ratios, 0.0), axis=0) / np.maximum(ok_cnt, 1), np.nan)
    ok = np.where(np.isfinite(r), np.clip(r / BLUR_MIN_RATIO, 0, 1) * (r <= BLUR_MAX_RATIO), 0.0)
    return float(max_pts * ok.mean())

