"""V4-D.1: Independent read-only scientific audit of V4-D metrics, configs, and subgroups."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

import numpy as np
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evaluation.data_loader import build_eval_windows, load_eval_dataset  # noqa: E402
from evaluation.official_ref import (  # noqa: E402
    BOX_ARABIAN_SEA,
    BOX_BAY_OF_BENGAL,
    CHANNELS,
    DILATE,
    MAX_SPEED_CELLS_PER_DAY,
    NLAT,
    NLON,
    box_mask,
    near_mask,
)

U10_IDX = CHANNELS.index("u10")
V10_IDX = CHANNELS.index("v10")


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_rev() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=REPO_ROOT, text=True).strip()
    except Exception:
        return "unknown"


def _mask_geometry(box: tuple[float, float, float, float]) -> dict[str, Any]:
    ii, jj = np.indices((NLAT, NLON))
    bm = box_mask(box)
    nm = near_mask(box)
    bi, bj = np.where(bm)
    dist = np.sqrt(((ii[..., None] - bi) ** 2 + (jj[..., None] - bj) ** 2)).min(axis=-1)
    by_lead = {}
    for k in range(10):
        far = dist > (DILATE + MAX_SPEED_CELLS_PER_DAY * (k + 1))
        reach_out = (~nm) & (~far)
        by_lead[f"day_{k+1}"] = {
            "radius_cells": float(DILATE + MAX_SPEED_CELLS_PER_DAY * (k + 1)),
            "box_cells": int(bm.sum()),
            "near_cells": int(nm.sum()),
            "outside_near_cells": int((~nm).sum()),
            "reachable_outside_near_cells": int(reach_out.sum()),
            "far_cells": int(far.sum()),
        }
    return {
        "total_grid_cells": int(NLAT * NLON),
        "box_cells": int(bm.sum()),
        "near_cells": int(nm.sum()),
        "outside_near_cells": int((~nm).sum()),
        "by_lead": by_lead,
    }


def main() -> int:
    v4d_lead = json.loads((REPO_ROOT / "reports" / "science" / "v4d_sensitivity_by_lead.json").read_text(encoding="utf-8"))
    v4d_seas = json.loads((REPO_ROOT / "reports" / "science" / "v4d_seasonal_dynamics.json").read_text(encoding="utf-8"))

    # 1. Mask geometry & energy reconciliation
    geom_arab = _mask_geometry(BOX_ARABIAN_SEA)
    geom_bay = _mask_geometry(BOX_BAY_OF_BENGAL)

    recs = v4d_lead["records"]
    cands = ("H1", "C1", "C2", "C3-A", "C3-B")

    energy_traj: dict[str, Any] = {}
    for intv in ("arabian_stall", "bay_warm"):
        energy_traj[intv] = {}
        for c in cands:
            leads_info = {}
            tot_list = []
            for ld in range(1, 11):
                sub = [r for r in recs if r["candidate"] == c and r["intervention"] == intv and r["lead"] == ld]
                tot_e = sum(r["mean_diff_energy"] for r in sub)
                near_e = sum(r["mean_near_energy"] for r in sub)
                far_e = sum(r["mean_far_energy"] for r in sub)
                out_e = tot_e - near_e
                wind_e = sum(r["mean_diff_energy"] for r in sub if r["channel"] in ("u10", "v10"))
                thermo_e = sum(r["mean_diff_energy"] for r in sub if r["channel"] in ("t2m", "tp", "msl", "tcwv"))
                tot_list.append(tot_e)
                leads_info[f"day_{ld}"] = {
                    "total_energy": round(tot_e, 6),
                    "near_energy": round(near_e, 6),
                    "outside_near_energy": round(out_e, 6),
                    "reachable_outside_energy": round(out_e - far_e, 6),
                    "far_energy": round(far_e, 6),
                    "near_pct": round(100.0 * near_e / max(tot_e, 1e-12), 4),
                    "outside_near_pct": round(100.0 * out_e / max(tot_e, 1e-12), 4),
                    "wind_energy": round(wind_e, 6),
                    "thermo_energy": round(thermo_e, 6),
                }
            deltas = [round(tot_list[i] - tot_list[i - 1], 6) for i in range(1, 10)]
            rebounds = [{"from_day": i + 1, "to_day": i + 2, "delta": d} for i, d in enumerate(deltas) if d > 0.0]
            energy_traj[intv][c] = {
                "by_lead": leads_info,
                "strictly_monotone_decreasing": len(rebounds) == 0,
                "lead_to_lead_deltas": deltas,
                "rebounds": rebounds,
            }

    # 2. Config & training manifest audit
    cfg_audit = {}
    for cid, cpath, lpath in (
        ("C1", "configs/ml/c1.yaml", "reports/science/c1_training_log.json"),
        ("C2", "configs/ml/c2.yaml", "reports/science/c2_training_log.json"),
        ("C3-A", "configs/ml/c3a.yaml", "reports/science/c3a_training_log.json"),
        ("C3-B", "configs/ml/c3b.yaml", "reports/science/c3b_training_log.json"),
    ):
        cfg = yaml.safe_load((REPO_ROOT / cpath).read_text(encoding="utf-8"))
        tlog = json.loads((REPO_ROOT / lpath).read_text(encoding="utf-8"))
        stages = [{"horizon": 1, "epochs": cfg["stage1_epochs"], "lr_scale": 1.0}] + cfg["rollout_curriculum"]
        cfg_audit[cid] = {
            "config_path": cpath,
            "config_sha256": _sha256(REPO_ROOT / cpath),
            "seed": cfg["seed"],
            "batch_size": cfg["batch_size"],
            "optimizer": cfg["optimizer"],
            "scheduler": cfg["scheduler"],
            "total_epochs": sum(s["epochs"] for s in stages),
            "curriculum": stages,
            "loss_weights": cfg["loss_weights"],
            "step_weighting_effective": cfg["loss_weights"].get("step_weighting", "uniform"),
            "channel_weights_effective": cfg["loss_weights"].get("channel_weights", [1.0] * 6),
            "checkpoint_sha256": tlog["checkpoint_sha256"],
            "best_val_loss": tlog["best_val_loss"],
            "elapsed_seconds": tlog["elapsed_seconds"],
        }

    # 3. Wind dynamics audit (leads 1, 2, 4, 8, 10)
    wind_audit = {}
    for c in cands:
        wd = v4d_lead["candidate_summaries"][c]["arabian_wind_dynamics_by_lead"]
        wind_audit[c] = {
            f"day_{ld}": {
                "u10_pert_remaining_frac": round(wd[f"day_{ld}"]["u10_pert_remaining_frac"], 6),
                "v10_pert_remaining_frac": round(wd[f"day_{ld}"]["v10_pert_remaining_frac"], 6),
                "wind_cosine_sim_mean": round(wd[f"day_{ld}"]["wind_cosine_sim_mean"], 6),
                "wind_sign_reversal_rate": round(wd[f"day_{ld}"]["wind_sign_reversal_rate"], 6),
            }
            for ld in (1, 2, 4, 8, 10)
        }

    # 4. Subgroup overlap & dependence audit
    data_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "data.yaml").read_text(encoding="utf-8"))
    ds_cfg = data_cfg["dataset"]
    nc_path = (REPO_ROOT / ds_cfg["external_data_dir"] / ds_cfg["nc_filename"]).resolve()
    dataset = load_eval_dataset(nc_path, data_cfg["splits"])
    windows = build_eval_windows(dataset, "val", history_days=3, horizon_days=10)
    arab_box = box_mask(BOX_ARABIAN_SEA)

    jjas = np.array([dataset.dates[s + 2].month in (6, 7, 8, 9) for s, _ in windows])
    u10_m = np.array([float(dataset.data_phys[s + 2, U10_IDX][arab_box].mean()) for s, _ in windows])
    v10_m = np.array([float(dataset.data_phys[s + 2, V10_IDX][arab_box].mean()) for s, _ in windows])
    sw = (u10_m > 0.0) & (v10_m > 0.0)
    ne = (u10_m < 0.0) & (v10_m < 0.0)
    wspd = np.array(
        [
            float(np.sqrt(dataset.data_phys[s + 2, U10_IDX][arab_box] ** 2 + dataset.data_phys[s + 2, V10_IDX][arab_box] ** 2).mean())
            for s, _ in windows
        ]
    )
    high_wind = wspd > float(np.quantile(wspd, 2.0 / 3.0))

    overlap_audit = {
        "n_windows": len(windows),
        "jjas_count": int(jjas.sum()),
        "non_jjas_count": int((~jjas).sum()),
        "sw_monsoon_count": int(sw.sum()),
        "ne_winter_count": int(ne.sum()),
        "high_wind_count": int(high_wind.sum()),
        "jjas_and_sw_monsoon": int((jjas & sw).sum()),
        "non_jjas_and_sw_monsoon": int((~jjas & sw).sum()),
        "jjas_and_ne_winter": int((jjas & ne).sum()),
        "non_jjas_and_ne_winter": int((~jjas & ne).sum()),
        "jjas_and_high_wind": int((jjas & high_wind).sum()),
        "sw_monsoon_and_high_wind": int((sw & high_wind).sum()),
        "overlap_autocorrelation_note": "Consecutive daily 3+10-day windows overlap by 12/13 days (effective independent samples << 718).",
    }

    reconciliation = {
        "provenance": {
            "git_rev": _git_rev(),
            "official_ref_sha256": _sha256(REPO_ROOT / "evaluation" / "official_ref.py"),
            "investigate_v4d_sha256": _sha256(REPO_ROOT / "scripts" / "science" / "investigate_v4d.py"),
            "v4d_lead_json_sha256": _sha256(REPO_ROOT / "reports" / "science" / "v4d_sensitivity_by_lead.json"),
            "v4d_seasonal_json_sha256": _sha256(REPO_ROOT / "reports" / "science" / "v4d_seasonal_dynamics.json"),
        },
        "official_constants": {
            "DILATE": DILATE,
            "MAX_SPEED_CELLS_PER_DAY": MAX_SPEED_CELLS_PER_DAY,
            "LOCAL_MIN_FRAC": 0.60,
            "PROPAGATES_OUT_GROWTH_MULT": 1.5,
            "PROPAGATES_LATE_OUT_MIN_FRAC_OF_PEAK": 0.02,
            "TELEPORT_MAX_FAR_FRAC": 0.05,
        },
        "mask_geometry": {"arabian_sea": geom_arab, "bay_of_bengal": geom_bay},
        "energy_trajectories": energy_traj,
        "subgroup_overlap_audit": overlap_audit,
    }

    cand_dynamics = {
        "config_and_training_audit": cfg_audit,
        "wind_dynamics_audit": wind_audit,
        "arabian_failure_decomposition": {c: v4d_lead["candidate_summaries"][c]["arabian_failure_decomposition"] for c in cands},
        "zero_shock_max_abs_diff": {c: v4d_lead["candidate_summaries"][c]["zero_shock_max_abs_diff"] for c in cands},
        "seasonal_records_count": len(v4d_seas["records"]),
    }

    (REPO_ROOT / "reports" / "science" / "v4d1_metric_reconciliation.json").write_text(
        json.dumps(reconciliation, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    (REPO_ROOT / "reports" / "science" / "v4d1_candidate_dynamics.json").write_text(
        json.dumps(cand_dynamics, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print("Wrote v4d1_metric_reconciliation.json and v4d1_candidate_dynamics.json")
    print("Arabian geometry d1:", geom_arab["by_lead"]["day_1"], "d4:", geom_arab["by_lead"]["day_4"])
    for c in cands:
        et = energy_traj["arabian_stall"][c]
        print(f"Arabian {c}: monotone={et['strictly_monotone_decreasing']} rebounds={et['rebounds']}")
    print("Overlap:", overlap_audit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

