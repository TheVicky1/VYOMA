"""Reproducible V3.5 Deep Scientific Investigation & Manual Verification script.

Does NOT modify any checkpoints, artifacts, or training/transform code.
Outputs:
  - reports/science/v35_manual_cases.json
  - reports/science/v35_metrics.json
  - reports/science/v35_figures/*.png
"""

from __future__ import annotations

import datetime as dt
import json
from pathlib import Path
import platform
import sys
import time
import tracemalloc
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
import xarray as xr
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data_tools.audit import EXPECTED_CHANNELS  # noqa: E402
from data_tools.splits import assign_split_indices, build_consecutive_windows, parse_split_specs  # noqa: E402
from inference.engine import load_engine  # noqa: E402
from inference.transforms import TP_INDEX, normalize_dynamic_np, normalize_static_np  # noqa: E402
from training.losses import compute_step_loss  # noqa: E402

LEADS = (1, 2, 4, 8, 10, 14)
EXTENT = [65.0, 101.0, 6.0, 38.0]  # lon 65.5..100.5, lat 6.5..37.5


def _doy_index(ts: pd.Timestamp) -> int:
    ref = dt.date(2000, ts.month, ts.day)
    return (ref - dt.date(2000, 1, 1)).days


def compute_train_climatology(data_phys: np.ndarray, dates: pd.DatetimeIndex, train_idx: np.ndarray, smooth_days: int = 15) -> np.ndarray:
    """Compute 366-slot circular-smoothed seasonal climatology strictly from 2005-2017 training data."""
    clim = np.zeros((366, 6, 32, 36), dtype=np.float64)
    cnt = np.zeros(366, dtype=np.float64)
    for i in train_idx:
        k = _doy_index(dates[i])
        clim[k] += data_phys[i]
        cnt[k] += 1.0
    clim /= np.maximum(cnt, 1.0)[:, None, None, None]
    h = smooth_days // 2
    out = np.zeros_like(clim)
    for k in range(366):
        out[k] = np.mean([clim[(k + o) % 366] for o in range(-h, h + 1)], axis=0)
    return out.astype(np.float32)


def _rmse_per_channel(pred: np.ndarray, truth: np.ndarray) -> dict[str, float]:
    return {
        ch: float(np.sqrt(np.mean((pred[i] - truth[i]) ** 2)))
        for i, ch in enumerate(EXPECTED_CHANNELS)
    }


def _heavy_rain_stats(pred_tp: np.ndarray, truth_tp: np.ndarray) -> dict[str, Any]:
    p_hit = pred_tp > 10.0
    t_hit = truth_tp > 10.0
    hits = int(np.sum(p_hit & t_hit))
    misses = int(np.sum((~p_hit) & t_hit))
    fa = int(np.sum(p_hit & (~t_hit)))
    denom = hits + misses + fa
    csi = float(hits / denom) if denom > 0 else None
    return {"hits": hits, "misses": misses, "false_alarms": fa, "csi": csi}


def _select_diverse_cases(
    data_phys: np.ndarray,
    dates: pd.DatetimeIndex,
    train_windows: list[tuple[int, int]],
    val_windows: list[tuple[int, int]],
) -> list[dict[str, Any]]:
    """Select 6 diverse 3-day windows deterministically from train and val splits."""
    def score_window(w: tuple[int, int], fn) -> float:
        last_obs = w[0] + 2
        return float(fn(data_phys[last_obs]))

    cases = [
        ("train_heavy_rain", "train", max(train_windows, key=lambda w: score_window(w, lambda x: x[TP_INDEX].max()))),
        ("val_heavy_rain", "val", max(val_windows, key=lambda w: score_window(w, lambda x: x[TP_INDEX].mean()))),
        ("val_low_rain", "val", min(val_windows, key=lambda w: score_window(w, lambda x: x[TP_INDEX].mean()))),
        ("val_high_temp_grad", "val", max(val_windows, key=lambda w: score_window(w, lambda x: x[0].std()))),
        ("val_high_moisture", "val", max(val_windows, key=lambda w: score_window(w, lambda x: x[5].mean()))),
        ("val_strong_wind", "val", max(val_windows, key=lambda w: score_window(w, lambda x: np.sqrt(x[2]**2 + x[3]**2).mean()))),
    ]
    out = []
    for name, split, (s_idx, e_idx) in cases:
        last_obs = s_idx + 2
        doy = int(dates[last_obs].dayofyear)
        ang = 2.0 * np.pi * doy / 365.0
        out.append({
            "case_id": name,
            "split": split,
            "start_idx": int(s_idx),
            "end_idx": int(e_idx),
            "history_dates": [dates[s_idx + k].strftime("%Y-%m-%d") for k in range(3)],
            "target_dates": [dates[s_idx + 3 + k].strftime("%Y-%m-%d") for k in range(14)],
            "doy_sincos": [float(np.sin(ang)), float(np.cos(ang))],
        })
    return out


def _plot_case_channel(
    fig_path: Path,
    case_id: str,
    lead: int,
    ch_name: str,
    unit: str,
    init_last: np.ndarray,
    truth: np.ndarray,
    pred: np.ndarray,
    persist: np.ndarray,
) -> None:
    abs_err = np.abs(pred - truth)
    diff_pers = pred - persist

    vmin = float(min(init_last.min(), truth.min(), pred.min(), persist.min()))
    vmax = float(max(init_last.max(), truth.max(), pred.max(), persist.max()))
    if vmax <= vmin:
        vmax = vmin + 1e-3
    dmax = float(max(np.abs(diff_pers).max(), 1e-3))

    cmap = "YlGnBu" if ch_name in ("tp", "tcwv") else "viridis"
    fig, axes = plt.subplots(2, 3, figsize=(13, 7.5), constrained_layout=True)
    panels = [
        (axes[0, 0], init_last, "Initial Observed (Day 0)", cmap, vmin, vmax),
        (axes[0, 1], truth, f"Ground Truth (Day +{lead})", cmap, vmin, vmax),
        (axes[0, 2], pred, f"Model Prediction (Day +{lead})", cmap, vmin, vmax),
        (axes[1, 0], abs_err, f"|Pred - Truth| ({unit})", "magma", 0.0, float(max(abs_err.max(), 1e-3))),
        (axes[1, 1], persist, f"Persistence (Day +{lead})", cmap, vmin, vmax),
        (axes[1, 2], diff_pers, f"Model - Persistence ({unit})", "RdBu_r", -dmax, dmax),
    ]
    for ax, arr, title, cm, lo, hi in panels:
        im = ax.imshow(arr, origin="lower", extent=EXTENT, cmap=cm, vmin=lo, vmax=hi, aspect="auto")
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("Lon (°E)")
        ax.set_ylabel("Lat (°N)")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    fig.suptitle(f"{case_id} | {ch_name} ({unit}) | Lead Day +{lead}", fontsize=12, fontweight="bold")
    fig.savefig(fig_path, dpi=130)
    plt.close(fig)


def _plot_wind_vectors(
    fig_path: Path,
    case_id: str,
    lead: int,
    truth_u: np.ndarray,
    truth_v: np.ndarray,
    pred_u: np.ndarray,
    pred_v: np.ndarray,
) -> None:
    lat = np.arange(6.5, 37.5 + 1e-9, 1.0)
    lon = np.arange(65.5, 100.5 + 1e-9, 1.0)
    spd_t = np.sqrt(truth_u**2 + truth_v**2)
    spd_p = np.sqrt(pred_u**2 + pred_v**2)
    vmax = float(max(spd_t.max(), spd_p.max(), 1e-3))

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), constrained_layout=True)
    for ax, spd, u, v, title in [
        (axes[0], spd_t, truth_u, truth_v, f"Truth Wind (Day +{lead})"),
        (axes[1], spd_p, pred_u, pred_v, f"Model Wind (Day +{lead})"),
    ]:
        im = ax.imshow(spd, origin="lower", extent=EXTENT, cmap="viridis", vmin=0.0, vmax=vmax, aspect="auto")
        ax.quiver(lon[::2], lat[::2], u[::2, ::2], v[::2, ::2], color="white", scale=150)
        ax.set_title(title)
        ax.set_xlabel("Lon (°E)")
        ax.set_ylabel("Lat (°N)")
        fig.colorbar(im, ax=ax, label="m/s", fraction=0.046, pad=0.04)

    fig.suptitle(f"{case_id} | 10m Wind Vectors (m/s) | Lead Day +{lead}", fontsize=12, fontweight="bold")
    fig.savefig(fig_path, dpi=130)
    plt.close(fig)


def main() -> int:
    data_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "data.yaml").read_text(encoding="utf-8"))
    ds_cfg = data_cfg["dataset"]
    sp_cfg = data_cfg["splits"]

    nc_path = (REPO_ROOT / ds_cfg["external_data_dir"] / ds_cfg["nc_filename"]).resolve()
    with xr.open_dataset(nc_path) as ds:
        data_phys = np.asarray(ds["data"].values, dtype=np.float32)
        static_phys = np.asarray(ds["static"].values, dtype=np.float32)
        dates = pd.to_datetime(ds["time"].values).normalize()

    specs = parse_split_specs(sp_cfg)
    split_idx = assign_split_indices(dates, specs)
    train_windows = build_consecutive_windows(dates, split_idx["train"], 3, 14)
    val_windows = build_consecutive_windows(dates, split_idx["val"], 3, 14)

    clim_366 = compute_train_climatology(data_phys, dates, split_idx["train"])
    cases = _select_diverse_cases(data_phys, dates, train_windows, val_windows)

    # Cold load timing & memory
    tracemalloc.start()
    t0 = time.perf_counter()
    engine = load_engine(REPO_ROOT / "artifacts", device="cpu")
    cold_load_ms = (time.perf_counter() - t0) * 1000.0
    _, load_peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    meta = engine.metadata()
    units = meta["units"]
    land_mask = static_phys[0] >= 0.5
    ocean_mask = ~land_mask

    fig_dir = REPO_ROOT / "reports" / "science" / "v35_figures"
    fig_dir.mkdir(parents=True, exist_ok=True)

    case_results: list[dict[str, Any]] = []
    # Aggregate diagnostics across all 6 cases by lead
    agg_leads: dict[int, dict[str, Any]] = {lead: {"model_rmse": [], "pers_rmse": [], "clim_rmse": [], "var_ratio": [], "grad_ratio": [], "zero_rain_frac_pred": [], "zero_rain_frac_truth": [], "heavy_model": [], "heavy_pers": [], "heavy_clim": [], "day_change": [], "land_rmse_t2m": [], "ocean_rmse_t2m": [], "edge_rmse_t2m": [], "interior_rmse_t2m": []} for lead in LEADS}

    for case in cases:
        s_idx = case["start_idx"]
        hist = data_phys[s_idx : s_idx + 3].copy()
        truth_14 = data_phys[s_idx + 3 : s_idx + 17].copy()
        phase = np.asarray(case["doy_sincos"], dtype=np.float32)

        pred_14 = engine.rollout(hist, phase, 14, delta_physical=None)

        lead_summary: dict[str, Any] = {}
        for lead in LEADS:
            k = lead - 1
            p_k = pred_14[k]
            t_k = truth_14[k]
            pers_k = hist[-1]
            clim_k = clim_366[_doy_index(dates[s_idx + 3 + k])]

            m_rmse = _rmse_per_channel(p_k, t_k)
            p_rmse = _rmse_per_channel(pers_k, t_k)
            c_rmse = _rmse_per_channel(clim_k, t_k)

            var_rat = {
                ch: float(np.var(p_k[i]) / max(float(np.var(t_k[i])), 1e-12))
                for i, ch in enumerate(EXPECTED_CHANNELS)
            }
            # Spatial gradient ratio
            grad_p = np.abs(np.diff(p_k, axis=-1)).mean(axis=(1, 2)) + np.abs(np.diff(p_k, axis=-2)).mean(axis=(1, 2))
            grad_t = np.abs(np.diff(t_k, axis=-1)).mean(axis=(1, 2)) + np.abs(np.diff(t_k, axis=-2)).mean(axis=(1, 2))
            grad_rat = {ch: float(grad_p[i] / max(float(grad_t[i]), 1e-12)) for i, ch in enumerate(EXPECTED_CHANNELS)}

            hm = _heavy_rain_stats(p_k[TP_INDEX], t_k[TP_INDEX])
            hp = _heavy_rain_stats(pers_k[TP_INDEX], t_k[TP_INDEX])
            hc = _heavy_rain_stats(clim_k[TP_INDEX], t_k[TP_INDEX])

            agg_leads[lead]["model_rmse"].append(m_rmse)
            agg_leads[lead]["pers_rmse"].append(p_rmse)
            agg_leads[lead]["clim_rmse"].append(c_rmse)
            agg_leads[lead]["var_ratio"].append(var_rat)
            agg_leads[lead]["grad_ratio"].append(grad_rat)
            agg_leads[lead]["zero_rain_frac_pred"].append(float(np.mean(p_k[TP_INDEX] <= 1e-6)))
            agg_leads[lead]["zero_rain_frac_truth"].append(float(np.mean(t_k[TP_INDEX] <= 1e-6)))
            agg_leads[lead]["heavy_model"].append(hm)
            agg_leads[lead]["heavy_pers"].append(hp)
            agg_leads[lead]["heavy_clim"].append(hc)
            prev = hist[-1] if k == 0 else pred_14[k - 1]
            agg_leads[lead]["day_change"].append(float(np.mean(np.abs(p_k[0] - prev[0]))))
            agg_leads[lead]["land_rmse_t2m"].append(float(np.sqrt(np.mean((p_k[0][land_mask] - t_k[0][land_mask]) ** 2))))
            agg_leads[lead]["ocean_rmse_t2m"].append(float(np.sqrt(np.mean((p_k[0][ocean_mask] - t_k[0][ocean_mask]) ** 2))))
            edge_m = np.zeros((32, 36), dtype=bool)
            edge_m[0, :] = edge_m[-1, :] = edge_m[:, 0] = edge_m[:, -1] = True
            agg_leads[lead]["edge_rmse_t2m"].append(float(np.sqrt(np.mean((p_k[0][edge_m] - t_k[0][edge_m]) ** 2))))
            agg_leads[lead]["interior_rmse_t2m"].append(float(np.sqrt(np.mean((p_k[0][~edge_m] - t_k[0][~edge_m]) ** 2))))

            lead_summary[f"day_{lead}"] = {
                "model_rmse": m_rmse,
                "persistence_rmse": p_rmse,
                "climatology_rmse": c_rmse,
                "variance_ratio": var_rat,
                "gradient_ratio": grad_rat,
                "heavy_rain": {"model": hm, "persistence": hp, "climatology": hc},
                "pred_stats": {
                    ch: {
                        "mean": float(p_k[i].mean()),
                        "std": float(p_k[i].std()),
                        "min": float(p_k[i].min()),
                        "max": float(p_k[i].max()),
                        "q50": float(np.median(p_k[i])),
                    }
                    for i, ch in enumerate(EXPECTED_CHANNELS)
                },
            }

        case_results.append({**case, "leads": lead_summary})

        # Generate offline visualizations for 3 diverse cases at Day 4 & Day 8
        if case["case_id"] in ("val_heavy_rain", "val_low_rain", "val_strong_wind"):
            for lead in (4, 8):
                k = lead - 1
                for ch_i, ch_name in ((0, "t2m"), (1, "tp"), (5, "tcwv")):
                    _plot_case_channel(
                        fig_dir / f"{case['case_id']}_day{lead}_{ch_name}.png",
                        case["case_id"],
                        lead,
                        ch_name,
                        units[ch_i],
                        hist[-1, ch_i],
                        truth_14[k, ch_i],
                        pred_14[k, ch_i],
                        hist[-1, ch_i],
                    )
                _plot_wind_vectors(
                    fig_dir / f"{case['case_id']}_day{lead}_wind.png",
                    case["case_id"],
                    lead,
                    truth_14[k, 2],
                    truth_14[k, 3],
                    pred_14[k, 2],
                    pred_14[k, 3],
                )

    # Summary lead-wise plot
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), constrained_layout=True)
    for ch in ("t2m", "tp"):
        ax = axes[0] if ch == "t2m" else axes[1]
        m_vals = [float(np.mean([r[ch] for r in agg_leads[lead]["model_rmse"]])) for lead in LEADS]
        p_vals = [float(np.mean([r[ch] for r in agg_leads[lead]["pers_rmse"]])) for lead in LEADS]
        c_vals = [float(np.mean([r[ch] for r in agg_leads[lead]["clim_rmse"]])) for lead in LEADS]
        ax.plot(LEADS, m_vals, marker="o", label="MonsoonResCNN")
        ax.plot(LEADS, p_vals, marker="s", linestyle="--", label="Persistence")
        ax.plot(LEADS, c_vals, marker="^", linestyle=":", label="Train Climatology")
        ax.set_title(f"{ch} Mean RMSE Across 6 Cases")
        ax.set_xlabel("Lead (days)")
        ax.set_ylabel("Physical RMSE")
        ax.legend()
    fig.savefig(fig_dir / "summary_rmse_by_lead.png", dpi=130)
    plt.close(fig)

    # Model internals inspection (weights, grad norms, residual contribution, dead activations)
    model = engine._model
    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    weight_stats = {
        name: {"shape": list(p.shape), "mean": float(p.mean()), "std": float(p.std()), "abs_max": float(p.abs().max())}
        for name, p in model.named_parameters()
    }

    # Gradient norm probe on 16 validation samples
    val_batch_idx = [w[0] for w in val_windows[:16]]
    h_batch = np.stack([data_phys[i : i + 3] for i in val_batch_idx], axis=0)
    t_batch = np.stack([data_phys[i + 3] for i in val_batch_idx], axis=0)
    h_norm = torch.from_numpy(normalize_dynamic_np(h_batch, engine._transform_params))
    t_norm = torch.from_numpy(normalize_dynamic_np(t_batch, engine._transform_params))
    st_norm = torch.from_numpy(normalize_static_np(static_phys, engine._transform_params))
    ph_batch = torch.tensor([[np.sin(2*np.pi*dates[i+2].dayofyear/365), np.cos(2*np.pi*dates[i+2].dayofyear/365)] for i in val_batch_idx], dtype=torch.float32)

    model.zero_grad(set_to_none=True)
    pred_probe = model(h_norm, st_norm, ph_batch)
    loss_probe = compute_step_loss(pred_probe, t_norm)
    loss_probe.backward()
    grad_norms = {
        name: float(p.grad.norm().item())
        for name, p in model.named_parameters()
        if p.grad is not None
    }
    model.zero_grad(set_to_none=True)

    with torch.inference_mode():
        res_ratio = float((pred_probe - h_norm[:, -1]).norm() / max(float(h_norm[:, -1].norm()), 1e-12))

    # Latency profile (isolated from data loading & plotting)
    sample_hist = data_phys[val_windows[0][0] : val_windows[0][0] + 3].copy()
    sample_phase = np.asarray(cases[1]["doy_sincos"], dtype=np.float32)
    _ = engine.rollout(sample_hist, sample_phase, 10)  # warmup
    perf: dict[str, Any] = {"cold_load_ms": round(cold_load_ms, 3), "cold_load_tracemalloc_peak_mb": round(load_peak_bytes / (1024 * 1024), 3)}
    for h_step in (1, 4, 10, 14):
        latencies = []
        tracemalloc.start()
        for _ in range(10):
            s = time.perf_counter()
            _ = engine.rollout(sample_hist, sample_phase, h_step)
            latencies.append((time.perf_counter() - s) * 1000.0)
        _, roll_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        perf[f"rollout_h{h_step}"] = {
            "median_ms": round(float(np.median(latencies)), 3),
            "p95_ms": round(float(np.percentile(latencies, 95)), 3),
            "max_ms": round(float(np.max(latencies)), 3),
            "tracemalloc_peak_mb": round(roll_peak / (1024 * 1024), 3),
        }

    # Aggregate metrics JSON
    agg_summary = {}
    for lead in LEADS:
        agg_summary[f"day_{lead}"] = {
            "mean_model_rmse": {ch: round(float(np.mean([r[ch] for r in agg_leads[lead]["model_rmse"]])), 4) for ch in EXPECTED_CHANNELS},
            "mean_persistence_rmse": {ch: round(float(np.mean([r[ch] for r in agg_leads[lead]["pers_rmse"]])), 4) for ch in EXPECTED_CHANNELS},
            "mean_climatology_rmse": {ch: round(float(np.mean([r[ch] for r in agg_leads[lead]["clim_rmse"]])), 4) for ch in EXPECTED_CHANNELS},
            "mean_variance_ratio": {ch: round(float(np.mean([r[ch] for r in agg_leads[lead]["var_ratio"]])), 4) for ch in EXPECTED_CHANNELS},
            "mean_gradient_ratio": {ch: round(float(np.mean([r[ch] for r in agg_leads[lead]["grad_ratio"]])), 4) for ch in EXPECTED_CHANNELS},
            "mean_zero_rain_frac_pred": round(float(np.mean(agg_leads[lead]["zero_rain_frac_pred"])), 4),
            "mean_zero_rain_frac_truth": round(float(np.mean(agg_leads[lead]["zero_rain_frac_truth"])), 4),
            "mean_t2m_day_to_day_change_k": round(float(np.mean(agg_leads[lead]["day_change"])), 4),
            "mean_t2m_land_rmse": round(float(np.mean(agg_leads[lead]["land_rmse_t2m"])), 4),
            "mean_t2m_ocean_rmse": round(float(np.mean(agg_leads[lead]["ocean_rmse_t2m"])), 4),
            "mean_t2m_edge_rmse": round(float(np.mean(agg_leads[lead]["edge_rmse_t2m"])), 4),
            "mean_t2m_interior_rmse": round(float(np.mean(agg_leads[lead]["interior_rmse_t2m"])), 4),
        }

    metrics_doc = {
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "torch": torch.__version__,
            "numpy": np.__version__,
        },
        "checkpoint_sha256": meta["checkpoint_sha256"],
        "aggregate_by_lead": agg_summary,
        "model_internals": {
            "total_params": total_params,
            "trainable_params": trainable_params,
            "residual_delta_to_last_norm_ratio": round(res_ratio, 4),
            "grad_norms": grad_norms,
            "weight_stats_summary": {k: {"std": round(v["std"], 4), "abs_max": round(v["abs_max"], 4)} for k, v in weight_stats.items()},
        },
        "performance": perf,
    }

    (REPO_ROOT / "reports" / "science" / "v35_manual_cases.json").write_text(
        json.dumps({"checkpoint_sha256": meta["checkpoint_sha256"], "cases": case_results}, indent=2) + "\n",
        encoding="utf-8",
    )
    (REPO_ROOT / "reports" / "science" / "v35_metrics.json").write_text(
        json.dumps(metrics_doc, indent=2) + "\n",
        encoding="utf-8",
    )
    print("V3.5 investigation complete. Wrote v35_manual_cases.json, v35_metrics.json, and figures.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

