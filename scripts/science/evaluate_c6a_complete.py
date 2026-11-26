"""Complete C6-A vs C3-A vs C5-A scientific comparison, 2000-rep block bootstrap, trained diagnostics, and operational benchmark."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import time
import tracemalloc

import numpy as np
import pandas as pd
import torch
import xarray as xr
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data_tools.audit import EXPECTED_CHANNELS  # noqa: E402
from data_tools.splits import build_consecutive_windows, parse_split_specs  # noqa: E402
from evaluation.official_ref import BOX_BAY_OF_BENGAL, make_shock  # noqa: E402
from inference.engine import load_engine  # noqa: E402
from inference.transforms import (  # noqa: E402
    advance_phase,
    denormalize_dynamic_np,
    normalize_dynamic_np,
    normalize_static_np,
)

BOOTSTRAP_SEED = 20261126
BOOTSTRAP_REPS = 2000
BLOCK_LEN = 14
LEADS = (1, 4, 8, 10)


def _moving_block_bootstrap_diff(
    a: np.ndarray,
    b: np.ndarray,
    *,
    block_len: int = BLOCK_LEN,
    n_reps: int = BOOTSTRAP_REPS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, object]:
    """Paired 14-day moving-block bootstrap for mean(a - b)."""
    diff = np.asarray(a, dtype=np.float64) - np.asarray(b, dtype=np.float64)
    n = len(diff)
    rng = np.random.default_rng(seed)
    n_blocks = int(np.ceil(n / block_len))
    max_start = n - block_len

    boot_means = np.empty(n_reps, dtype=np.float64)
    for r in range(n_reps):
        starts = rng.integers(0, max_start + 1, size=n_blocks)
        idx = np.concatenate([np.arange(s, s + block_len) for s in starts])[:n]
        boot_means[r] = diff[idx].mean()

    ci_low, ci_high = np.percentile(boot_means, [2.5, 97.5])
    return {
        "n_windows": int(n),
        "block_len": int(block_len),
        "n_replicates": int(n_reps),
        "seed": int(seed),
        "mean_a": float(np.mean(a)),
        "mean_b": float(np.mean(b)),
        "mean_diff": float(diff.mean()),
        "ci95_low": float(ci_low),
        "ci95_high": float(ci_high),
        "distinguishable_from_zero": bool(ci_low > 0.0 or ci_high < 0.0),
    }


def _batched_rollout(
    engine,
    hist_phys: np.ndarray,
    phases: np.ndarray,
    steps: int = 10,
    delta_phys: np.ndarray | None = None,
    batch_size: int = 64,
) -> np.ndarray:
    """Fast batched CPU rollout matching ClimateEngine transforms & phase progression."""
    model = engine._model
    params = engine._transform_params
    static_norm = torch.from_numpy(normalize_static_np(engine._static_physical, params))
    n = hist_phys.shape[0]
    out_all = np.empty((n, steps, 6, 32, 36), dtype=np.float32)

    with torch.inference_mode():
        for start in range(0, n, batch_size):
            end = min(start + batch_size, n)
            h_chunk = hist_phys[start:end].copy()
            if delta_phys is not None:
                if delta_phys.ndim == 4:
                    h_chunk[:, -1] = h_chunk[:, -1] + delta_phys[start:end]
                else:
                    h_chunk[:, -1] = h_chunk[:, -1] + delta_phys[None, ...]
            h_norm = np.stack([normalize_dynamic_np(h, params) for h in h_chunk], axis=0)
            cur_hist = torch.from_numpy(h_norm)
            cur_phases = [tuple(map(float, p)) for p in phases[start:end]]
            preds = []
            for _ in range(steps):
                ph_t = torch.tensor(cur_phases, dtype=torch.float32)
                nxt = model(cur_hist, static_norm, ph_t)
                preds.append(nxt.cpu().numpy())
                cur_hist = torch.cat([cur_hist[:, 1:], nxt.unsqueeze(1)], dim=1)
                cur_phases = [advance_phase(p, 1) for p in cur_phases]
            pred_norm = np.stack(preds, axis=1)  # [B, steps, 6, 32, 36]
            for i in range(end - start):
                out_all[start + i] = denormalize_dynamic_np(pred_norm[i], params)
    return out_all


def _radial_high_low_ratio(arr: np.ndarray) -> float:
    """2D FFT high-freq (r > 8) / low-freq (0 < r <= 4) power ratio."""
    # arr: [B, H, W]
    fft = np.fft.fftshift(np.fft.fft2(arr - arr.mean(axis=(-2, -1), keepdims=True), axes=(-2, -1)), axes=(-2, -1))
    power = (fft.real**2 + fft.imag**2).mean(axis=0)
    cy, cx = power.shape[0] // 2, power.shape[1] // 2
    yy, xx = np.ogrid[: power.shape[0], : power.shape[1]]
    rr = np.sqrt((yy - cy) ** 2 + (xx - cx) ** 2)
    low = power[(rr > 0) & (rr <= 4.0)].mean()
    high = power[rr > 8.0].mean()
    return float(high / (low + 1e-12))


def _dilation3_lattice_contrast(arr: np.ndarray) -> float:
    """Mean squared diff at lag 1 vs lag 3 (ratio < 1 indicates 3-grid checkerboard/lattice)."""
    dx1 = np.mean((arr[..., :, 1:] - arr[..., :, :-1]) ** 2)
    dy1 = np.mean((arr[..., 1:, :] - arr[..., :-1, :]) ** 2)
    dx3 = np.mean((arr[..., :, 3:] - arr[..., :, :-3]) ** 2)
    dy3 = np.mean((arr[..., 3:, :] - arr[..., :-3, :]) ** 2)
    return float((dx1 + dy1) / (dx3 + dy3 + 1e-12))


def _architecture_diagnostics(
    engines: dict[str, object],
    hist_sample: np.ndarray,
    targ_sample: np.ndarray,
    phase_sample: np.ndarray,
) -> dict[str, object]:
    """Compute trained ERF, residual spectra, FD energy, boundary/corner, and lattice contrast."""
    results: dict[str, object] = {}
    border_mask = np.zeros((32, 36), dtype=bool)
    border_mask[:3, :] = True
    border_mask[-3:, :] = True
    border_mask[:, :3] = True
    border_mask[:, -3:] = True
    corner_mask = np.zeros((32, 36), dtype=bool)
    corner_mask[:3, :3] = True
    corner_mask[:3, -3:] = True
    corner_mask[-3:, :3] = True
    corner_mask[-3:, -3:] = True

    cy, cx = 16, 18
    yy, xx = np.ogrid[:32, :36]
    cheb = np.maximum(np.abs(yy - cy), np.abs(xx - cx))

    for name, eng in engines.items():
        preds = _batched_rollout(eng, hist_sample, phase_sample, steps=10, batch_size=24)
        res_d1 = preds[:, 0] - targ_sample[:, 0]  # [N, 6, 32, 36]
        res_d10 = preds[:, 9] - targ_sample[:, 9]

        ch_diag: dict[str, object] = {}
        for ci, ch in enumerate(EXPECTED_CHANNELS):
            r1 = res_d1[:, ci]
            r10 = res_d10[:, ci]
            fd1 = float(np.mean((r1[:, :, 1:] - r1[:, :, :-1]) ** 2) + np.mean((r1[:, 1:, :] - r1[:, :-1, :]) ** 2))
            fd10 = float(np.mean((r10[:, :, 1:] - r10[:, :, :-1]) ** 2) + np.mean((r10[:, 1:, :] - r10[:, :-1, :]) ** 2))
            ch_diag[ch] = {
                "day1_residual_fd_energy": fd1,
                "day10_residual_fd_energy": fd10,
                "day1_residual_hf_lf_ratio": _radial_high_low_ratio(r1),
                "day10_residual_hf_lf_ratio": _radial_high_low_ratio(r10),
                "day1_dilation3_lattice_contrast": _dilation3_lattice_contrast(r1),
                "day10_dilation3_lattice_contrast": _dilation3_lattice_contrast(r10),
                "day10_border_rms": float(np.sqrt(np.mean(r10[:, border_mask] ** 2))),
                "day10_interior_rms": float(np.sqrt(np.mean(r10[:, ~border_mask] ** 2))),
                "day10_corner_rms": float(np.sqrt(np.mean(r10[:, corner_mask] ** 2))),
            }

        # Learned ERF at (16, 18) for Day-1 tp (ch=1) and t2m (ch=0)
        params = eng._transform_params
        static_norm = torch.from_numpy(normalize_static_np(eng._static_physical, params))
        h_norm = np.stack([normalize_dynamic_np(h, params) for h in hist_sample[:8]], axis=0)
        h_t = torch.tensor(h_norm, dtype=torch.float32, requires_grad=True)
        ph_t = torch.tensor(phase_sample[:8], dtype=torch.float32)

        erf_summary: dict[str, dict[str, float]] = {}
        for ch_idx, ch_label in ((0, "t2m_day1"), (1, "tp_day1")):
            if h_t.grad is not None:
                h_t.grad.zero_()
            out = eng._model(h_t, static_norm, ph_t)
            target_scalar = out[:, ch_idx, cy, cx].sum()
            target_scalar.backward()
            grad_map = h_t.grad.detach().abs().sum(dim=(0, 1, 2)).numpy()  # [32, 36]
            total = float(grad_map.sum()) + 1e-12
            erf_summary[ch_label] = {
                f"r_le_{r}": float(grad_map[cheb <= r].sum() / total)
                for r in (1, 3, 5, 10, 15, 18)
            }

        results[name] = {
            "n_sample_windows": int(len(hist_sample)),
            "channels": ch_diag,
            "learned_erf_center_16_18": erf_summary,
        }
    return results


def _operational_benchmark(artifact_dirs: dict[str, Path]) -> dict[str, object]:
    sample = json.loads((REPO_ROOT / "demo_inputs" / "sample_initial_state.json").read_text(encoding="utf-8"))
    hist = np.array(sample["init_states"], dtype=np.float32)
    phase = sample["doy_sincos"]

    results: dict[str, object] = {}
    for name, art_dir in artifact_dirs.items():
        t0 = time.perf_counter_ns()
        eng = load_engine(art_dir, device="cpu")
        load_ms = (time.perf_counter_ns() - t0) / 1e6

        for _ in range(3):
            eng.rollout(hist, phase, steps=10)

        lat_ms = []
        for _ in range(20):
            ts = time.perf_counter_ns()
            out = eng.rollout(hist, phase, steps=10)
            lat_ms.append((time.perf_counter_ns() - ts) / 1e6)

        tracemalloc.start()
        out_det_a = eng.rollout(hist, phase, steps=10)
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        out_det_b = eng.rollout(hist, phase, steps=10)

        arr = np.array(lat_ms, dtype=np.float64)
        payload_bytes = len(json.dumps({"forecast": out.tolist()}).encode("utf-8"))
        results[name] = {
            "load_engine_ms": float(load_ms),
            "rollout_10step_mean_ms": float(arr.mean()),
            "rollout_10step_median_ms": float(np.median(arr)),
            "rollout_10step_p95_ms": float(np.percentile(arr, 95)),
            "rollout_10step_max_ms": float(arr.max()),
            "tracemalloc_peak_kb": float(peak_bytes / 1024.0),
            "serialized_json_bytes": int(payload_bytes),
            "serialized_json_mib": float(payload_bytes / (1024 * 1024)),
            "deterministic_exact": bool(np.array_equal(out_det_a, out_det_b)),
            "meets_10step_under_5s": bool(arr.max() < 5000.0),
            "meets_output_under_80mib": bool(payload_bytes < 80 * 1024 * 1024),
        }
    return results


def main() -> None:
    # 1. Load official V4-A and V4-B JSON reports
    val_reports = {
        "c3a": json.loads((REPO_ROOT / "reports/science/c3a_val_benchmark.json").read_text(encoding="utf-8")),
        "c5a": json.loads((REPO_ROOT / "reports/science/c5a_retry_val_benchmark.json").read_text(encoding="utf-8")),
        "c6a": json.loads((REPO_ROOT / "reports/science/c6a_val_benchmark.json").read_text(encoding="utf-8")),
    }
    shock_reports = {
        "c3a": json.loads((REPO_ROOT / "reports/science/c3a_shock_benchmark.json").read_text(encoding="utf-8")),
        "c5a": json.loads((REPO_ROOT / "reports/science/c5a_retry_shock_benchmark.json").read_text(encoding="utf-8")),
        "c6a": json.loads((REPO_ROOT / "reports/science/c6a_shock_benchmark.json").read_text(encoding="utf-8")),
    }

    v4_comparison: dict[str, object] = {}
    for name in ("c3a", "c5a", "c6a"):
        vr = val_reports[name]
        sr = shock_reports[name]["shock_diagnostics"]
        v4_comparison[name] = {
            "official_forecast_points_diagnostic": vr["official_forecast_points_diagnostic"],
            "leads": {
                lead: {
                    "unweighted_rmse": vr["per_lead_metrics"][lead]["unweighted_rmse"],
                    "lat_weighted_rmse": vr["per_lead_metrics"][lead]["lat_weighted_rmse"],
                    "skill_vs_best": vr["per_lead_metrics"][lead]["skill_vs_best"],
                    "skill_vs_climatology": vr["per_lead_metrics"][lead]["skill_vs_climatology"],
                    "rain_csi": vr["rain_contingency"][lead]["model"]["csi"],
                    "rain_csi_skill_vs_best": vr["rain_contingency"][lead]["csi_skill_vs_best"],
                }
                for lead in ("day_1", "day_4", "day_8", "day_10")
            },
            "v4b_shocks": {
                "mean_causality_points_out_of_15": sr["mean_causality_points_out_of_15"],
                "warm_ocean_bay": {
                    "pass_counts": sr["warm_ocean_bay"]["pass_counts"],
                    "means": sr["warm_ocean_bay"]["means"],
                    "max_z_overall": sr["warm_ocean_bay"]["max_z_overall"],
                },
                "monsoon_stall_arabian": {
                    "pass_counts": sr["monsoon_stall_arabian"]["pass_counts"],
                    "means": sr["monsoon_stall_arabian"]["means"],
                    "max_z_overall": sr["monsoon_stall_arabian"]["max_z_overall"],
                },
                "zero_shock_control": sr["zero_shock_control"],
            },
        }
    (REPO_ROOT / "reports/science/c6a_v4_comparison.json").write_text(
        json.dumps(v4_comparison, indent=2), encoding="utf-8"
    )

    # 2. Load validation split (2018-2019 ONLY) for per-window metrics & bootstrap
    data_cfg = yaml.safe_load((REPO_ROOT / "configs/ml/data.yaml").read_text(encoding="utf-8"))
    ds_cfg = data_cfg["dataset"]
    nc_path = (REPO_ROOT / ds_cfg["external_data_dir"] / ds_cfg["nc_filename"]).resolve()
    specs = parse_split_specs(data_cfg["splits"])
    with xr.open_dataset(nc_path) as ds:
        all_dates = pd.to_datetime(ds["time"].values).normalize()
        val_mask = (all_dates >= specs["val"].start) & (all_dates <= specs["val"].end)
        val_idx = np.flatnonzero(val_mask)
        val_data = np.asarray(ds["data"].isel(time=val_idx).values, dtype=np.float32)
        val_dates = all_dates[val_idx]

    val_windows = build_consecutive_windows(val_dates, np.arange(len(val_dates)), history_days=3, horizon_days=10)
    assert len(val_windows) == 718
    hist_all = np.stack([val_data[s : s + 3] for s, _ in val_windows], axis=0)
    targ_all = np.stack([val_data[s + 3 : s + 13] for s, _ in val_windows], axis=0)
    doys = val_dates[[s + 2 for s, _ in val_windows]].dayofyear.to_numpy(dtype=np.float64)
    angles = 2.0 * np.pi * doys / 365.0
    phases_all = np.stack([np.sin(angles), np.cos(angles)], axis=1).astype(np.float32)

    artifact_dirs = {
        "c3a": REPO_ROOT / "artifacts",
        "c5a": REPO_ROOT / "artifacts/candidates/c5/c5a_retry",
        "c6a": REPO_ROOT / "artifacts/candidates/c6/c6a",
    }
    engines = {name: load_engine(p, device="cpu") for name, p in artifact_dirs.items()}

    # Per-window forecast & shock metrics across all 718 windows
    per_window: dict[str, dict[str, list[float]]] = {}
    stats_payload = json.loads((REPO_ROOT / ds_cfg["external_data_dir"] / ds_cfg["stats_filename"]).read_text(encoding="utf-8"))
    channel_stds = np.asarray(stats_payload["std"], dtype=np.float32)
    delta_bay = np.stack(
        [make_shock("warm_ocean", hist_all[i, -1], BOX_BAY_OF_BENGAL) for i in range(len(hist_all))],
        axis=0,
    )

    for name, eng in engines.items():
        preds = _batched_rollout(eng, hist_all, phases_all, steps=10, batch_size=64)
        err = preds - targ_all  # [718, 10, 6, 32, 36]
        t2m_d1_rmse = np.sqrt(np.mean(err[:, 0, 0] ** 2, axis=(-2, -1)))
        t2m_d8_rmse = np.sqrt(np.mean(err[:, 7, 0] ** 2, axis=(-2, -1)))
        t2m_d10_rmse = np.sqrt(np.mean(err[:, 9, 0] ** 2, axis=(-2, -1)))
        tp_d1_rmse = np.sqrt(np.mean(err[:, 0, 1] ** 2, axis=(-2, -1)))
        tp_d10_rmse = np.sqrt(np.mean(err[:, 9, 1] ** 2, axis=(-2, -1)))

        # Per-window CSI for tp >= 10 mm/day at day 1 and day 10
        def _win_csi(p_tp: np.ndarray, t_tp: np.ndarray) -> np.ndarray:
            hits = ((p_tp >= 10.0) & (t_tp >= 10.0)).sum(axis=(-2, -1))
            misses = ((p_tp < 10.0) & (t_tp >= 10.0)).sum(axis=(-2, -1))
            fa = ((p_tp >= 10.0) & (t_tp < 10.0)).sum(axis=(-2, -1))
            denom = hits + misses + fa
            return np.where(denom > 0, hits / np.maximum(denom, 1), np.nan)

        csi_d1 = _win_csi(preds[:, 0, 1], targ_all[:, 0, 1])
        csi_d10 = _win_csi(preds[:, 9, 1], targ_all[:, 9, 1])

        # Bay warm-ocean max_z across 718 windows
        preds_bay = _batched_rollout(eng, hist_all, phases_all, steps=10, delta_phys=delta_bay, batch_size=64)
        diff_bay_z = (preds_bay - preds) / channel_stds[None, None, :, None, None]
        bay_max_z = np.abs(diff_bay_z).max(axis=(1, 2, 3, 4))

        per_window[name] = {
            "t2m_day1_rmse": t2m_d1_rmse.tolist(),
            "t2m_day8_rmse": t2m_d8_rmse.tolist(),
            "t2m_day10_rmse": t2m_d10_rmse.tolist(),
            "tp_day1_rmse": tp_d1_rmse.tolist(),
            "tp_day10_rmse": tp_d10_rmse.tolist(),
            "tp_day1_csi": np.nan_to_num(csi_d1, nan=0.0).tolist(),
            "tp_day10_csi": np.nan_to_num(csi_d10, nan=0.0).tolist(),
            "t2m_day10_var_ratio": [row[0] for row in val_reports[name]["per_lead_metrics"]["day_10"]["spatial_variance"]["per_window_ratios"]],
            "tp_day10_var_ratio": [row[1] for row in val_reports[name]["per_lead_metrics"]["day_10"]["spatial_variance"]["per_window_ratios"]],
            "bay_warm_ocean_max_z": bay_max_z.tolist(),
        }

    (REPO_ROOT / "reports/science/c6a_per_window_metrics.json").write_text(
        json.dumps(per_window, indent=2), encoding="utf-8"
    )

    # 3. Paired 14-day moving-block bootstrap (2,000 replicates, seed=20261126)
    bootstrap: dict[str, dict[str, object]] = {"c6a_vs_c3a": {}, "c6a_vs_c5a": {}}
    for metric_key in per_window["c6a"]:
        bootstrap["c6a_vs_c3a"][metric_key] = _moving_block_bootstrap_diff(
            per_window["c6a"][metric_key], per_window["c3a"][metric_key]
        )
        bootstrap["c6a_vs_c5a"][metric_key] = _moving_block_bootstrap_diff(
            per_window["c6a"][metric_key], per_window["c5a"][metric_key]
        )
    (REPO_ROOT / "reports/science/c6a_bootstrap_comparisons.json").write_text(
        json.dumps(bootstrap, indent=2), encoding="utf-8"
    )

    # 4. Trained architecture diagnostics on 24 evenly-spaced validation windows
    sample_idx = np.linspace(0, len(val_windows) - 1, 24, dtype=int)
    arch_diag = _architecture_diagnostics(
        engines, hist_all[sample_idx], targ_all[sample_idx], phases_all[sample_idx]
    )
    (REPO_ROOT / "reports/science/c6a_trained_architecture_diagnostics.json").write_text(
        json.dumps(arch_diag, indent=2), encoding="utf-8"
    )

    # 5. Operational performance
    op_bench = _operational_benchmark({"c3a": artifact_dirs["c3a"], "c6a": artifact_dirs["c6a"]})
    (REPO_ROOT / "reports/science/c6a_serving_benchmarks.json").write_text(
        json.dumps(op_bench, indent=2), encoding="utf-8"
    )
    print("Complete C6-A scientific & operational evaluation finished.", flush=True)


if __name__ == "__main__":
    main()
