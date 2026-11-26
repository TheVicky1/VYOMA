"""V4-D: Rigorous Arabian Sea & Bay of Bengal shock propagation investigation across all 5 candidates.

Strictly read-only diagnostic on the 2018-2019 validation partition (718 windows).
Never accesses the sealed 2020-2021 test partition, never modifies checkpoints or configs.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

import numpy as np
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evaluation.data_loader import build_eval_windows, load_eval_dataset, phase_for_date  # noqa: E402
from evaluation.official_ref import (  # noqa: E402
    BOX_ARABIAN_SEA,
    BOX_BAY_OF_BENGAL,
    CHANNELS,
    DILATE,
    MAX_SPEED_CELLS_PER_DAY,
    NLAT,
    NLON,
    STABLE_MAX_STD,
    box_mask,
    causality_checks,
    make_shock,
    near_mask,
)
from evaluation.shocks import SHOCK_STEPS, _load_eval_std, _strict_physical_validity  # noqa: E402
from inference.engine import load_engine  # noqa: E402

U10_INDEX = CHANNELS.index("u10")
V10_INDEX = CHANNELS.index("v10")

CANDIDATES = [
    ("H1", "checkpoints/model.pt", "artifacts"),
    ("C1", "checkpoints/candidates/c1/model.pt", "artifacts/candidates/c1"),
    ("C2", "checkpoints/candidates/c2/model.pt", "artifacts/candidates/c2"),
    ("C3-A", "checkpoints/candidates/c3/c3a/model.pt", "artifacts/candidates/c3/c3a"),
    ("C3-B", "checkpoints/candidates/c3/c3b/model.pt", "artifacts/candidates/c3/c3b"),
]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_rev() -> str:
    try:
        out = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True)
        return out.strip()
    except Exception:
        return "unknown"


def _far_masks(box: tuple[float, float, float, float], steps: int) -> list[np.ndarray]:
    ii, jj = np.indices((NLAT, NLON))
    boxm = box_mask(box)
    bi, bj = np.where(boxm)
    dist = np.sqrt(((ii[..., None] - bi) ** 2 + (jj[..., None] - bj) ** 2)).min(axis=-1)
    return [dist > (DILATE + MAX_SPEED_CELLS_PER_DAY * (k + 1)) for k in range(steps)]


def _tertile_labels(values: np.ndarray) -> tuple[list[str], dict[str, float]]:
    q33, q67 = np.quantile(values, [1.0 / 3.0, 2.0 / 3.0])
    labels = ["low" if v <= q33 else ("medium" if v <= q67 else "high") for v in values]
    return labels, {"q33": float(q33), "q67": float(q67), "min": float(values.min()), "max": float(values.max())}


def _wind_dir_label(u: float, v: float) -> str:
    if u > 0.0 and v > 0.0:
        return "SW_monsoon"
    if u < 0.0 and v < 0.0:
        return "NE_winter"
    return "transitional"


def _clean_float(val: float) -> float | None:
    if not np.isfinite(val):
        return None
    return float(val)


def main() -> int:
    t0 = time.perf_counter()
    data_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "data.yaml").read_text(encoding="utf-8"))
    ds_cfg = data_cfg["dataset"]
    data_dir = (REPO_ROOT / ds_cfg["external_data_dir"]).resolve()
    nc_path = data_dir / ds_cfg["nc_filename"]
    stats_path = data_dir / ds_cfg["stats_filename"]

    dataset = load_eval_dataset(nc_path, data_cfg["splits"])
    windows = build_eval_windows(dataset, "val", history_days=3, horizon_days=SHOCK_STEPS)
    n_win = len(windows)
    std, std_source = _load_eval_std(stats_path)
    print(f"Loaded val windows: {n_win} | std_source={std_source}")

    # Precompute window metadata & initial Arabian Sea atmospheric regime features
    arab_box = box_mask(BOX_ARABIAN_SEA)
    arab_near = near_mask(BOX_ARABIAN_SEA)
    bay_near = near_mask(BOX_BAY_OF_BENGAL)
    arab_far_masks = _far_masks(BOX_ARABIAN_SEA, SHOCK_STEPS)
    bay_far_masks = _far_masks(BOX_BAY_OF_BENGAL, SHOCK_STEPS)

    win_dates = [dataset.dates[s + 2] for s, _ in windows]
    init_u10 = np.array([float(dataset.data_phys[s + 2, U10_INDEX][arab_box].mean()) for s, _ in windows])
    init_v10 = np.array([float(dataset.data_phys[s + 2, V10_INDEX][arab_box].mean()) for s, _ in windows])
    init_wspd = np.array(
        [
            float(
                np.sqrt(
                    dataset.data_phys[s + 2, U10_INDEX][arab_box] ** 2
                    + dataset.data_phys[s + 2, V10_INDEX][arab_box] ** 2
                ).mean()
            )
            for s, _ in windows
        ]
    )
    init_msl = np.array([float(dataset.data_phys[s + 2, 4][arab_box].mean()) for s, _ in windows])
    init_tcwv = np.array([float(dataset.data_phys[s + 2, 5][arab_box].mean()) for s, _ in windows])

    wspd_labels, wspd_q = _tertile_labels(init_wspd)
    tcwv_labels, tcwv_q = _tertile_labels(init_tcwv)
    msl_labels, msl_q = _tertile_labels(init_msl)

    win_groups: list[dict[str, str]] = []
    for i, d in enumerate(win_dates):
        win_groups.append(
            {
                "season": "JJAS" if d.month in (6, 7, 8, 9) else "non_JJAS",
                "year": str(d.year),
                "wind_regime": wspd_labels[i],
                "wind_dir": _wind_dir_label(init_u10[i], init_v10[i]),
                "tcwv_regime": tcwv_labels[i],
                "msl_regime": msl_labels[i],
            }
        )

    provenance = {
        "git_rev": _git_rev(),
        "data_yaml_sha256": _sha256(REPO_ROOT / "configs" / "ml" / "data.yaml"),
        "official_ref_sha256": _sha256(REPO_ROOT / "evaluation" / "official_ref.py"),
        "nc_sha256": dataset.nc_sha256,
        "val_dates_sha256": hashlib.sha256(
            "\n".join(d.strftime("%Y-%m-%d") for d in dataset.dates[dataset.split_indices["val"]]).encode("utf-8")
        ).hexdigest(),
        "split": "val",
        "window_count": n_win,
        "std_source": std_source,
        "std_values": [float(x) for x in std],
        "regime_thresholds": {"wind_speed": wspd_q, "tcwv": tcwv_q, "msl": msl_q},
    }

    lead_records: list[dict[str, Any]] = []
    seasonal_records: list[dict[str, Any]] = []
    candidate_summaries: dict[str, Any] = {}

    for cand_name, ckpt_rel, art_rel in CANDIDATES:
        ckpt_path = REPO_ROOT / ckpt_rel
        art_path = REPO_ROOT / art_rel
        if not ckpt_path.is_file():
            raise FileNotFoundError(f"Missing required checkpoint: {ckpt_path}")
        ckpt_sha = _sha256(ckpt_path)
        engine = load_engine(art_path, device="cpu")
        print(f"Running V4-D for {cand_name} (sha256={ckpt_sha[:12]}...)...")

        # Accumulators for Arabian & Bay: [n_win, 10, 6]
        arab_mean_z = np.zeros((n_win, SHOCK_STEPS, 6), dtype=np.float64)
        arab_max_z = np.zeros((n_win, SHOCK_STEPS, 6), dtype=np.float64)
        arab_mean_phys = np.zeros((n_win, SHOCK_STEPS, 6), dtype=np.float64)
        arab_signed_box_phys = np.zeros((n_win, SHOCK_STEPS, 6), dtype=np.float64)
        arab_tot_e = np.zeros((n_win, SHOCK_STEPS, 6), dtype=np.float64)
        arab_near_e = np.zeros((n_win, SHOCK_STEPS, 6), dtype=np.float64)
        arab_far_e = np.zeros((n_win, SHOCK_STEPS, 6), dtype=np.float64)
        arab_u10_rem_frac = np.zeros((n_win, SHOCK_STEPS), dtype=np.float64)
        arab_v10_rem_frac = np.zeros((n_win, SHOCK_STEPS), dtype=np.float64)
        arab_wind_cos = np.zeros((n_win, SHOCK_STEPS), dtype=np.float64)
        arab_wind_sign_rev = np.zeros((n_win, SHOCK_STEPS), dtype=np.bool_)

        bay_mean_z = np.zeros((n_win, SHOCK_STEPS, 6), dtype=np.float64)
        bay_max_z = np.zeros((n_win, SHOCK_STEPS, 6), dtype=np.float64)
        bay_mean_phys = np.zeros((n_win, SHOCK_STEPS, 6), dtype=np.float64)
        bay_tot_e = np.zeros((n_win, SHOCK_STEPS, 6), dtype=np.float64)
        bay_near_e = np.zeros((n_win, SHOCK_STEPS, 6), dtype=np.float64)
        bay_far_e = np.zeros((n_win, SHOCK_STEPS, 6), dtype=np.float64)

        arab_checks: list[dict[str, Any]] = []
        bay_checks: list[dict[str, Any]] = []
        arab_phys_valid = np.zeros(n_win, dtype=np.bool_)
        bay_phys_valid = np.zeros(n_win, dtype=np.bool_)
        zero_max_abs = 0.0

        for idx, (start_idx, _end_idx) in enumerate(windows):
            hist = dataset.data_phys[start_idx : start_idx + 3].copy()
            phase = phase_for_date(dataset.dates[start_idx + 2])
            prime = engine.rollout(hist, phase=phase, steps=SHOCK_STEPS, delta_physical=None)

            # Zero-shock control
            d_null = make_shock("null", hist[-1], std)
            null_out = engine.rollout(hist, phase=phase, steps=SHOCK_STEPS, delta_physical=d_null)
            zero_max_abs = max(zero_max_abs, float(np.abs(null_out - prime).max()))

            # Arabian Sea stall
            d_arab = make_shock("monsoon_stall", hist[-1], std)
            out_arab = engine.rollout(hist, phase=phase, steps=SHOCK_STEPS, delta_physical=d_arab)
            chk_a = causality_checks(prime, out_arab, BOX_ARABIAN_SEA, std)
            arab_checks.append(chk_a)
            arab_phys_valid[idx] = len(_strict_physical_validity(out_arab, SHOCK_STEPS)) == 0

            diff_a = out_arab - prime  # [10, 6, 32, 36]
            z_a = np.abs(diff_a) / std[None, :, None, None]
            e_a = (diff_a / std[None, :, None, None]) ** 2
            arab_mean_z[idx] = z_a.mean(axis=(2, 3))
            arab_max_z[idx] = z_a.max(axis=(2, 3))
            arab_mean_phys[idx] = np.abs(diff_a).mean(axis=(2, 3))
            arab_signed_box_phys[idx] = diff_a[:, :, arab_box].mean(axis=2)
            arab_tot_e[idx] = e_a.sum(axis=(2, 3))
            arab_near_e[idx] = e_a[:, :, arab_near].sum(axis=2)
            for k in range(SHOCK_STEPS):
                arab_far_e[idx, k] = e_a[k, :, arab_far_masks[k]].sum(axis=0)

            # Wind persistence & direction preservation inside Arabian Sea box
            du0 = d_arab[U10_INDEX][arab_box]
            dv0 = d_arab[V10_INDEX][arab_box]
            du0_norm = float(np.linalg.norm(du0))
            dv0_norm = float(np.linalg.norm(dv0))
            w0_vec = np.concatenate([du0, dv0])
            w0_norm = float(np.linalg.norm(w0_vec))
            for k in range(SHOCK_STEPS):
                duk = diff_a[k, U10_INDEX][arab_box]
                dvk = diff_a[k, V10_INDEX][arab_box]
                arab_u10_rem_frac[idx, k] = float(np.dot(duk, du0) / (du0_norm**2)) if du0_norm > 1e-12 else 0.0
                arab_v10_rem_frac[idx, k] = float(np.dot(dvk, dv0) / (dv0_norm**2)) if dv0_norm > 1e-12 else 0.0
                wk_vec = np.concatenate([duk, dvk])
                wk_norm = float(np.linalg.norm(wk_vec))
                cos_sim = float(np.dot(wk_vec, w0_vec) / (wk_norm * w0_norm)) if (wk_norm > 1e-12 and w0_norm > 1e-12) else 0.0
                arab_wind_cos[idx, k] = cos_sim
                arab_wind_sign_rev[idx, k] = cos_sim < 0.0

            # Bay of Bengal warm ocean
            d_bay = make_shock("warm_ocean", hist[-1], std)
            out_bay = engine.rollout(hist, phase=phase, steps=SHOCK_STEPS, delta_physical=d_bay)
            chk_b = causality_checks(prime, out_bay, BOX_BAY_OF_BENGAL, std)
            bay_checks.append(chk_b)
            bay_phys_valid[idx] = len(_strict_physical_validity(out_bay, SHOCK_STEPS)) == 0

            diff_b = out_bay - prime
            z_b = np.abs(diff_b) / std[None, :, None, None]
            e_b = (diff_b / std[None, :, None, None]) ** 2
            bay_mean_z[idx] = z_b.mean(axis=(2, 3))
            bay_max_z[idx] = z_b.max(axis=(2, 3))
            bay_mean_phys[idx] = np.abs(diff_b).mean(axis=(2, 3))
            bay_tot_e[idx] = e_b.sum(axis=(2, 3))
            bay_near_e[idx] = e_b[:, :, bay_near].sum(axis=2)
            for k in range(SHOCK_STEPS):
                bay_far_e[idx, k] = e_b[k, :, bay_far_masks[k]].sum(axis=0)

        # Record lead-by-lead & channel-by-channel metrics for both interventions
        for intv_name, mean_z, max_z, mean_p, tot_e, near_e, far_e, checks, phys_v in (
            ("arabian_stall", arab_mean_z, arab_max_z, arab_mean_phys, arab_tot_e, arab_near_e, arab_far_e, arab_checks, arab_phys_valid),
            ("bay_warm", bay_mean_z, bay_max_z, bay_mean_phys, bay_tot_e, bay_near_e, bay_far_e, bay_checks, bay_phys_valid),
        ):
            prop_rate = float(np.mean([c["propagates"] for c in checks]))
            stab_rate = float(np.mean([c["stable"] for c in checks]))
            notele_rate = float(np.mean([c["no_teleport"] for c in checks]))
            phys_rate = float(np.mean(phys_v))
            for k in range(SHOCK_STEPS):
                for ch_i, ch_name in enumerate(CHANNELS):
                    te = tot_e[:, k, ch_i]
                    ne = near_e[:, k, ch_i]
                    fe = far_e[:, k, ch_i]
                    near_pct = np.where(te > 1e-12, 100.0 * ne / np.maximum(te, 1e-12), 0.0)
                    lead_records.append(
                        {
                            "candidate": cand_name,
                            "checkpoint_sha256": ckpt_sha,
                            "intervention": intv_name,
                            "lead": k + 1,
                            "channel": ch_name,
                            "sample_count": n_win,
                            "mean_norm_diff": _clean_float(float(mean_z[:, k, ch_i].mean())),
                            "max_norm_diff": _clean_float(float(max_z[:, k, ch_i].max())),
                            "mean_phys_abs_diff": _clean_float(float(mean_p[:, k, ch_i].mean())),
                            "mean_diff_energy": _clean_float(float(te.mean())),
                            "mean_near_energy": _clean_float(float(ne.mean())),
                            "mean_far_energy": _clean_float(float(fe.mean())),
                            "mean_near_energy_pct": _clean_float(float(near_pct.mean())),
                            "overall_propagation_rate": _clean_float(prop_rate),
                            "overall_stable_rate": _clean_float(stab_rate),
                            "overall_no_teleport_rate": _clean_float(notele_rate),
                            "overall_physical_valid_rate": _clean_float(phys_rate),
                            "lead_within_5std_rate": _clean_float(float((max_z[:, k, ch_i] <= STABLE_MAX_STD).mean())),
                        }
                    )

        # Decompose Arabian propagation failure reasons (grows cond1, cond2, no_teleport)
        cond1_pass = 0
        cond2_pass = 0
        notele_pass = 0
        for idx, c in enumerate(arab_checks):
            tot_e_all = arab_tot_e[idx].sum(axis=1)  # [10]
            near_e_all = arab_near_e[idx].sum(axis=1)
            out_e_all = tot_e_all - near_e_all
            late = out_e_all[3:8].mean()
            if late > 1.5 * out_e_all[0] + 1e-12:
                cond1_pass += 1
            if late > 0.02 * max(tot_e_all.max(), 1e-12):
                cond2_pass += 1
            if c["no_teleport"]:
                notele_pass += 1

        candidate_summaries[cand_name] = {
            "checkpoint_sha256": ckpt_sha,
            "zero_shock_max_abs_diff": float(zero_max_abs),
            "arabian_failure_decomposition": {
                "n": n_win,
                "cond1_out_energy_grows_1p5x": cond1_pass,
                "cond2_late_out_gt_2pct_peak": cond2_pass,
                "no_teleport_pass": notele_pass,
                "propagates_pass": sum(1 for c in arab_checks if c["propagates"]),
                "localized_pass": sum(1 for c in arab_checks if c["localized"]),
                "stable_pass": sum(1 for c in arab_checks if c["stable"]),
                "physical_valid_pass": int(arab_phys_valid.sum()),
            },
            "arabian_wind_dynamics_by_lead": {
                f"day_{k+1}": {
                    "u10_pert_remaining_frac": float(arab_u10_rem_frac[:, k].mean()),
                    "v10_pert_remaining_frac": float(arab_v10_rem_frac[:, k].mean()),
                    "wind_cosine_sim_mean": float(arab_wind_cos[:, k].mean()),
                    "wind_sign_reversal_rate": float(arab_wind_sign_rev[:, k].mean()),
                    "signed_box_mean_diff_phys": {
                        ch: float(arab_signed_box_phys[:, k, ci].mean()) for ci, ch in enumerate(CHANNELS)
                    },
                }
                for k in range(SHOCK_STEPS)
            },
        }

        # Stratify seasonal / year / atmospheric regimes
        for intv_name, tot_e, checks in (
            ("arabian_stall", arab_tot_e, arab_checks),
            ("bay_warm", bay_tot_e, bay_checks),
        ):
            for group_dim in ("season", "year", "wind_regime", "wind_dir", "tcwv_regime", "msl_regime"):
                group_vals = sorted({g[group_dim] for g in win_groups})
                for gv in group_vals:
                    idxs = [i for i, g in enumerate(win_groups) if g[group_dim] == gv]
                    n_g = len(idxs)
                    pass_prop = [1.0 if checks[i]["propagates"] else 0.0 for i in idxs]
                    pass_all = [
                        1.0 if (checks[i]["nonzero"] and checks[i]["localized"] and checks[i]["propagates"] and checks[i]["stable"]) else 0.0
                        for i in idxs
                    ]
                    prop_mean = float(np.mean(pass_prop))
                    prop_se = float(np.sqrt(prop_mean * (1.0 - prop_mean) / max(n_g, 1)))
                    e_by_lead = [float(tot_e[idxs, k, :].sum(axis=1).mean()) for k in range(SHOCK_STEPS)]
                    seasonal_records.append(
                        {
                            "candidate": cand_name,
                            "intervention": intv_name,
                            "group_dimension": group_dim,
                            "group_value": gv,
                            "sample_count": n_g,
                            "propagation_pass_count": int(sum(pass_prop)),
                            "propagation_pass_rate": _clean_float(prop_mean),
                            "propagation_rate_se": _clean_float(prop_se),
                            "passed_all_rate": _clean_float(float(np.mean(pass_all))),
                            "mean_total_energy_by_lead": e_by_lead,
                        }
                    )

    out_lead = REPO_ROOT / "reports" / "science" / "v4d_sensitivity_by_lead.json"
    out_seas = REPO_ROOT / "reports" / "science" / "v4d_seasonal_dynamics.json"
    out_lead.write_text(
        json.dumps(
            {
                "provenance": provenance,
                "candidate_summaries": candidate_summaries,
                "records": lead_records,
            },
            indent=2,
            allow_nan=False,
        )
        + "\n",
        encoding="utf-8",
    )
    out_seas.write_text(
        json.dumps(
            {
                "provenance": provenance,
                "records": seasonal_records,
            },
            indent=2,
            allow_nan=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"V4-D investigation complete in {time.perf_counter() - t0:.1f}s")
    print(f"Wrote {out_lead} ({len(lead_records)} lead records)")
    print(f"Wrote {out_seas} ({len(seasonal_records)} subgroup records)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
