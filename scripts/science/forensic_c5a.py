"""Read-only forensic investigation of C3-A vs. C5-A (c5a_retry) on critical validation windows.

Investigates:
  - Group A: 26 newly propagating Arabian Sea windows
  - Group B: 14 Bay of Bengal stability-regression windows
  - Group D: 10 lost Arabian Sea propagation windows
Strictly read-only on 2018-2019 validation windows; never accesses 2020-2021 test.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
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


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _far_masks(box: tuple[float, float, float, float], steps: int) -> list[np.ndarray]:
    ii, jj = np.indices((NLAT, NLON))
    bi, bj = np.where(box_mask(box))
    dist = np.sqrt(((ii[..., None] - bi) ** 2 + (jj[..., None] - bj) ** 2)).min(axis=-1)
    return [dist > (DILATE + MAX_SPEED_CELLS_PER_DAY * (k + 1)) for k in range(steps)]


def _wind_dir(u: float, v: float) -> str:
    if u > 0.0 and v > 0.0:
        return "SW_monsoon"
    if u < 0.0 and v < 0.0:
        return "NE_winter"
    return "transitional"


def _detailed_shock_metrics(
    prime: np.ndarray,
    shock: np.ndarray,
    box: tuple[float, float, float, float],
    std: np.ndarray,
    far_masks: list[np.ndarray],
) -> dict[str, Any]:
    chk = causality_checks(prime, shock, box, std)
    diff = shock - prime
    z = np.abs(diff) / std[None, :, None, None]
    e = z**2
    near = near_mask(box)
    tot_e = e.sum(axis=(1, 2, 3))
    near_e = e[:, :, near].sum(axis=(1, 2))
    out_e = tot_e - near_e
    far_e = np.array([float(e[k, :, far_masks[k]].sum()) for k in range(SHOCK_STEPS)])
    late_out = float(out_e[3:8].mean())
    out_day1 = float(out_e[0])
    max_tot = float(tot_e.max())

    # Lead-wise max_z and dominant channel at each lead
    max_z_by_lead = [round(float(z[k].max()), 4) for k in range(SHOCK_STEPS)]
    dom_ch_by_lead = [CHANNELS[int(np.argmax(z[k].max(axis=(1, 2))))] for k in range(SHOCK_STEPS)]
    mean_z_by_lead_ch = {
        ch: [round(float(z[k, ci].mean()), 5) for k in range(SHOCK_STEPS)] for ci, ch in enumerate(CHANNELS)
    }
    energy_by_lead_ch = {
        ch: [round(float(e[k, ci].sum()), 4) for k in range(SHOCK_STEPS)] for ci, ch in enumerate(CHANNELS)
    }
    first_unstable_lead = next((k + 1 for k in range(SHOCK_STEPS) if float(z[k].max()) > STABLE_MAX_STD), None)

    return {
        "causality": {
            "nonzero": bool(chk["nonzero"]),
            "localized": bool(chk["localized"]),
            "propagates": bool(chk["propagates"]),
            "no_teleport": bool(chk["no_teleport"]),
            "stable": bool(chk["stable"]),
            "physical_valid": len(_strict_physical_validity(shock, SHOCK_STEPS)) == 0,
            "max_z": round(float(chk["max_z"]), 4),
            "near_frac_day1": round(float(chk["near_frac_day1"]), 4),
            "far_frac_max": round(float(chk["far_frac_max"]), 6),
        },
        "cond1_pass": bool(late_out > 1.5 * out_day1 + 1e-12),
        "cond2_pass": bool(late_out > 0.02 * max(max_tot, 1e-12)),
        "cond1_ratio": round(late_out / max(out_day1, 1e-12), 4),
        "cond2_ratio": round(late_out / max(max_tot, 1e-12), 5),
        "out_day1": round(out_day1, 4),
        "late_out_days4_8": round(late_out, 4),
        "max_total_energy": round(max_tot, 4),
        "total_energy_by_lead": [round(float(x), 4) for x in tot_e],
        "near_frac_by_lead": [round(float(near_e[k] / max(tot_e[k], 1e-12)), 4) for k in range(SHOCK_STEPS)],
        "far_energy_by_lead": [round(float(x), 6) for x in far_e],
        "max_z_by_lead": max_z_by_lead,
        "dominant_channel_by_lead": dom_ch_by_lead,
        "first_unstable_lead": first_unstable_lead,
        "mean_z_by_lead_ch": mean_z_by_lead_ch,
        "energy_by_lead_ch": energy_by_lead_ch,
    }


def main() -> int:
    t0 = time.perf_counter()
    c3a_sha = _sha256(REPO_ROOT / "checkpoints" / "model.pt")
    c5a_sha = _sha256(REPO_ROOT / "checkpoints" / "candidates" / "c5" / "c5a_retry" / "model.pt")
    assert c3a_sha == "502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8", c3a_sha
    assert c5a_sha == "35d2a35c0b98f0c53d884546d975616ccc7c1f47929391a16d3b3684f48e51e9", c5a_sha

    data_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "data.yaml").read_text(encoding="utf-8"))
    ds_cfg = data_cfg["dataset"]
    data_dir = (REPO_ROOT / ds_cfg["external_data_dir"]).resolve()
    nc_path = data_dir / ds_cfg["nc_filename"]
    stats_path = data_dir / ds_cfg["stats_filename"]
    dataset = load_eval_dataset(nc_path, data_cfg["splits"])
    std, _ = _load_eval_std(stats_path)
    wins = build_eval_windows(dataset, "val", history_days=3, horizon_days=SHOCK_STEPS)
    n_win = len(wins)

    eng_c3 = load_engine(REPO_ROOT / "artifacts" / "candidates" / "c3" / "c3a", device="cpu")
    eng_c5 = load_engine(REPO_ROOT / "artifacts" / "candidates" / "c5" / "c5a_retry", device="cpu")

    arab_box = box_mask(BOX_ARABIAN_SEA)
    bay_box = box_mask(BOX_BAY_OF_BENGAL)
    arab_far = _far_masks(BOX_ARABIAN_SEA, SHOCK_STEPS)
    bay_far = _far_masks(BOX_BAY_OF_BENGAL, SHOCK_STEPS)

    group_a_26: list[dict[str, Any]] = []
    group_b_14: list[dict[str, Any]] = []
    group_d_10: list[dict[str, Any]] = []

    print(f"Scanning {n_win} validation windows for C3-A vs C5-A critical groups...")
    for idx, (s, _e) in enumerate(wins):
        hist = dataset.data_phys[s : s + 3]
        init_d = dataset.dates[s + 2]
        start_d = dataset.dates[s]
        ph = phase_for_date(init_d)

        p3 = eng_c3.rollout(hist, ph, SHOCK_STEPS)
        p5 = eng_c5.rollout(hist, ph, SHOCK_STEPS)

        da = make_shock("monsoon_stall", hist[-1], std)
        a3 = eng_c3.rollout(hist, ph, SHOCK_STEPS, delta_physical=da)
        a5 = eng_c5.rollout(hist, ph, SHOCK_STEPS, delta_physical=da)
        ca3 = causality_checks(p3, a3, BOX_ARABIAN_SEA, std)
        ca5 = causality_checks(p5, a5, BOX_ARABIAN_SEA, std)

        db = make_shock("warm_ocean", hist[-1], std)
        b3 = eng_c3.rollout(hist, ph, SHOCK_STEPS, delta_physical=db)
        b5 = eng_c5.rollout(hist, ph, SHOCK_STEPS, delta_physical=db)
        cb3 = causality_checks(p3, b3, BOX_BAY_OF_BENGAL, std)
        cb5 = causality_checks(p5, b5, BOX_BAY_OF_BENGAL, std)

        is_gained_arb = (not ca3["propagates"]) and ca5["propagates"]
        is_lost_arb = ca3["propagates"] and (not ca5["propagates"])
        is_lost_bay_stab = cb3["stable"] and (not cb5["stable"])

        if not (is_gained_arb or is_lost_arb or is_lost_bay_stab):
            continue

        last = hist[-1]
        u_a = float(last[2][arab_box].mean())
        v_a = float(last[3][arab_box].mean())
        wspd_a = float(np.sqrt(last[2][arab_box] ** 2 + last[3][arab_box] ** 2).mean())
        base_meta = {
            "window_index": idx,
            "start_date": start_d.strftime("%Y-%m-%d"),
            "init_date": init_d.strftime("%Y-%m-%d"),
            "season": "JJAS" if init_d.month in (6, 7, 8, 9) else "non_JJAS",
            "year": int(init_d.year),
            "arabian_wind_dir": _wind_dir(u_a, v_a),
            "arabian_init_box_means": {ch: round(float(last[ci][arab_box].mean()), 4) for ci, ch in enumerate(CHANNELS)},
            "arabian_init_wind_speed_ms": round(wspd_a, 4),
            "bay_init_box_means": {ch: round(float(last[ci][bay_box].mean()), 4) for ci, ch in enumerate(CHANNELS)},
            "prime_diff_norm_by_lead_ch": {
                ch: [round(float((np.abs(p5[k, ci] - p3[k, ci]) / std[ci]).mean()), 5) for k in range(SHOCK_STEPS)]
                for ci, ch in enumerate(CHANNELS)
            },
        }

        if is_gained_arb or is_lost_arb:
            rec_a = {
                **base_meta,
                "c3a_arabian": _detailed_shock_metrics(p3, a3, BOX_ARABIAN_SEA, std, arab_far),
                "c5a_arabian": _detailed_shock_metrics(p5, a5, BOX_ARABIAN_SEA, std, arab_far),
            }
            if is_gained_arb:
                group_a_26.append(rec_a)
            if is_lost_arb:
                group_d_10.append(rec_a)

        if is_lost_bay_stab:
            rec_b = {
                **base_meta,
                "c3a_bay": _detailed_shock_metrics(p3, b3, BOX_BAY_OF_BENGAL, std, bay_far),
                "c5a_bay": _detailed_shock_metrics(p5, b5, BOX_BAY_OF_BENGAL, std, bay_far),
            }
            group_b_14.append(rec_b)

    def _agg_group(recs: list[dict[str, Any]], key3: str, key5: str) -> dict[str, Any]:
        if not recs:
            return {"count": 0}
        return {
            "count": len(recs),
            "seasons": {"JJAS": sum(1 for r in recs if r["season"] == "JJAS"), "non_JJAS": sum(1 for r in recs if r["season"] == "non_JJAS")},
            "years": {"2018": sum(1 for r in recs if r["year"] == 2018), "2019": sum(1 for r in recs if r["year"] == 2019)},
            "wind_dirs": {d: sum(1 for r in recs if r["arabian_wind_dir"] == d) for d in ("SW_monsoon", "NE_winter", "transitional")},
            "arabian_init_mean_wspd": round(float(np.mean([r["arabian_init_wind_speed_ms"] for r in recs])), 4),
            "bay_init_mean_t2m": round(float(np.mean([r["bay_init_box_means"]["t2m"] for r in recs])), 4),
            "bay_init_mean_tcwv": round(float(np.mean([r["bay_init_box_means"]["tcwv"] for r in recs])), 4),
            "c3a_mean_max_z": round(float(np.mean([r[key3]["causality"]["max_z"] for r in recs])), 4),
            "c5a_mean_max_z": round(float(np.mean([r[key5]["causality"]["max_z"] for r in recs])), 4),
            "c3a_mean_day1_e": round(float(np.mean([r[key3]["total_energy_by_lead"][0] for r in recs])), 4),
            "c5a_mean_day1_e": round(float(np.mean([r[key5]["total_energy_by_lead"][0] for r in recs])), 4),
            "c3a_mean_day4_e": round(float(np.mean([r[key3]["total_energy_by_lead"][3] for r in recs])), 4),
            "c5a_mean_day4_e": round(float(np.mean([r[key5]["total_energy_by_lead"][3] for r in recs])), 4),
            "c3a_mean_day8_e": round(float(np.mean([r[key3]["total_energy_by_lead"][7] for r in recs])), 4),
            "c5a_mean_day8_e": round(float(np.mean([r[key5]["total_energy_by_lead"][7] for r in recs])), 4),
            "c3a_mean_late_out": round(float(np.mean([r[key3]["late_out_days4_8"] for r in recs])), 4),
            "c5a_mean_late_out": round(float(np.mean([r[key5]["late_out_days4_8"] for r in recs])), 4),
            "c3a_cond1_pass": sum(1 for r in recs if r[key3]["cond1_pass"]),
            "c5a_cond1_pass": sum(1 for r in recs if r[key5]["cond1_pass"]),
            "c3a_cond2_pass": sum(1 for r in recs if r[key3]["cond2_pass"]),
            "c5a_cond2_pass": sum(1 for r in recs if r[key5]["cond2_pass"]),
        }

    comp = {
        "provenance": {"c3a_sha256": c3a_sha, "c5a_sha256": c5a_sha, "n_val_windows": n_win, "elapsed_seconds": round(time.perf_counter() - t0, 2)},
        "group_a_26_gained_arabian": _agg_group(group_a_26, "c3a_arabian", "c5a_arabian"),
        "group_b_14_lost_bay_stability": _agg_group(group_b_14, "c3a_bay", "c5a_bay"),
        "group_d_10_lost_arabian": _agg_group(group_d_10, "c3a_arabian", "c5a_arabian"),
    }

    out_dir = REPO_ROOT / "reports" / "science"
    (out_dir / "c5a_arabian_26_windows.json").write_text(json.dumps({"count": len(group_a_26), "windows": group_a_26}, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    (out_dir / "c5a_bay_14_windows.json").write_text(json.dumps({"count": len(group_b_14), "windows": group_b_14}, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    (out_dir / "c5a_arabian_10_lost_windows.json").write_text(json.dumps({"count": len(group_d_10), "windows": group_d_10}, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    (out_dir / "c5a_forensic_comparison.json").write_text(json.dumps(comp, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")

    print("Forensic scan complete:", len(group_a_26), len(group_b_14), len(group_d_10), "in", comp["provenance"]["elapsed_seconds"], "s")
    print("COMPARISON:", json.dumps(comp, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

