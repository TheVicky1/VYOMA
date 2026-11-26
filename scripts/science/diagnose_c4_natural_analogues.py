"""Read-only train-only natural-analogue diagnostics for C4 Phase 2."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd
import xarray as xr
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data_tools.splits import assign_split_indices, parse_split_specs  # noqa: E402
from evaluation.official_ref import BOX_ARABIAN_SEA, BOX_BAY_OF_BENGAL, CHANNELS, box_mask  # noqa: E402


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def state_features(data: np.ndarray) -> np.ndarray:
    """Summaries of observed final-day state; no future values enter this representation."""
    masks = [np.ones((32, 36), dtype=bool), box_mask(BOX_ARABIAN_SEA), box_mask(BOX_BAY_OF_BENGAL)]
    parts: list[np.ndarray] = []
    for mask in masks:
        values = data[:, :, mask]
        parts.extend([values.mean(axis=-1), values.std(axis=-1)])
    return np.concatenate(parts, axis=1).astype(np.float32)


def response_features(data: np.ndarray) -> np.ndarray:
    """Next-day observed changes over global, Arabian, and Bay regions."""
    delta = data[1:] - data[:-1]
    masks = [np.ones((32, 36), dtype=bool), box_mask(BOX_ARABIAN_SEA), box_mask(BOX_BAY_OF_BENGAL)]
    return np.concatenate([delta[:, :, mask].mean(axis=-1) for mask in masks], axis=1).astype(np.float32)


def circular_doy_distance(a: int, b: np.ndarray) -> np.ndarray:
    d = np.abs(b - a)
    return np.minimum(d, 365 - d)


def rmse(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.sqrt(np.mean((a - b) ** 2)))


def evaluate(
    feats: np.ndarray,
    outcomes: np.ndarray,
    dates: pd.DatetimeIndex,
    k: int,
    season_days: int,
    rng: np.random.Generator,
) -> dict[str, Any]:
    """Held-out-by-year analogue experiment within the training partition."""
    years = dates.year.to_numpy()
    query = np.where(years >= 2016)[0]
    donor = np.where(years <= 2015)[0]
    mean, std = feats[donor].mean(axis=0), feats[donor].std(axis=0).clip(1e-6)
    z = (feats - mean) / std

    y_scale = outcomes[donor].std(axis=0).clip(1e-6)
    preds: dict[str, list[np.ndarray]] = {name: [] for name in ("nearest", "random_season", "wind_mismatch", "persistence", "climatology")}
    actual: list[np.ndarray] = []
    distances: list[float] = []
    effective_neighbors: list[int] = []
    by_year: dict[str, list[float]] = {}

    doy = dates.dayofyear.to_numpy()
    wind = np.hypot(feats[:, 2 + 6 * 2], feats[:, 3 + 6 * 2])  # Arabian u10/v10 regional means
    for qi in query:
        allowed = donor[circular_doy_distance(int(doy[qi]), doy[donor]) <= season_days]
        if len(allowed) < k:
            continue
        dist = np.mean((z[allowed] - z[qi]) ** 2, axis=1)
        chosen = allowed[np.argsort(dist)[:k]]
        random_choice = rng.choice(allowed, size=k, replace=False)
        wind_far = allowed[np.argsort(np.abs(wind[allowed] - wind[qi]))[-k:]]
        clim = outcomes[allowed].mean(axis=0)

        preds["nearest"].append(outcomes[chosen].mean(axis=0))
        preds["random_season"].append(outcomes[random_choice].mean(axis=0))
        preds["wind_mismatch"].append(outcomes[wind_far].mean(axis=0))
        preds["persistence"].append(np.zeros_like(outcomes[qi]))
        preds["climatology"].append(clim)
        actual.append(outcomes[qi])
        distances.append(float(np.sqrt(dist[np.argsort(dist)[:k]].mean())))
        effective_neighbors.append(int(len(np.unique(chosen))))
        by_year.setdefault(str(years[qi]), []).append(float(np.mean((outcomes[chosen].mean(axis=0) - outcomes[qi]) ** 2)))

    truth = np.stack(actual)
    results = {name: rmse(np.stack(values) / y_scale, truth / y_scale) for name, values in preds.items()}
    return {
        "query_count": len(actual),
        "donor_count": int(len(donor)),
        "query_years": sorted(set(map(int, years[query]))),
        "season_window_days": season_days,
        "k": k,
        "normalized_response_rmse": results,
        "relative_to_persistence": {name: float(value / results["persistence"]) for name, value in results.items()},
        "mean_nearest_distance": float(np.mean(distances)),
        "distance_p90": float(np.quantile(distances, 0.9)),
        "mean_unique_neighbors": float(np.mean(effective_neighbors)),
        "year_mse": {year: float(np.mean(vals)) for year, vals in by_year.items()},
        "channels": list(CHANNELS),
        "response_layout": "mean next-day delta for each channel over [global, Arabian, Bay] regions",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="reports/science/c4_natural_analogue_diagnostics.json")
    args = parser.parse_args()

    cfg = yaml.safe_load((REPO_ROOT / "configs/ml/data.yaml").read_text(encoding="utf-8"))
    ds_cfg = cfg["dataset"]
    nc_path = (REPO_ROOT / ds_cfg["external_data_dir"] / ds_cfg["nc_filename"]).resolve()
    with xr.open_dataset(nc_path) as ds:
        data = np.asarray(ds["data"].values, dtype=np.float32)
        dates_all = pd.to_datetime(ds["time"].values).normalize()

    split = assign_split_indices(dates_all, parse_split_specs(cfg["splits"]))["train"]
    # A state at t predicts its observed t->t+1 transition. Both dates must remain training dates.
    idx = split[:-1]
    dates = dates_all[idx]
    x = state_features(data[idx])
    y = response_features(data[idx[0] : idx[-1] + 2])
    if len(x) != len(y):
        raise RuntimeError("state/response alignment failure")

    rng = np.random.default_rng(42)
    experiments = [
        evaluate(x, y, dates, k=k, season_days=season, rng=rng)
        for k in (1, 5, 10)
        for season in (31, 61)
    ]
    out = {
        "schema_version": "1.0.0",
        "purpose": "Read-only natural-analogue feasibility diagnostic; not counterfactual identification.",
        "provenance": {
            "dataset_sha256": sha256(nc_path),
            "data_config_sha256": sha256(REPO_ROOT / "configs/ml/data.yaml"),
            "script_sha256": sha256(Path(__file__)),
            "source_split": "train_only_2005_2017",
            "seed": 42,
        },
        "date_coverage": {
            "unique_training_dates": int(len(dates)),
            "first_state_date": dates[0].strftime("%Y-%m-%d"),
            "last_state_date": dates[-1].strftime("%Y-%m-%d"),
            "query_years": [2016, 2017],
            "temporal_dependence_note": "Daily states are autocorrelated; queries are reported by year and are not independent events.",
        },
        "matching_rules": {
            "representation": "observed final-day regional mean and standard deviation, globally and over official Arabian/Bay masks",
            "normalization": "donor-only z-score; all donors precede held-out query years",
            "outcome": "observed one-day regional mean change",
            "outcome_blind_selection": True,
            "self_match": "impossible: donors are 2005-2015, queries are 2016-2017",
            "future_features": False,
            "sealed_validation_or_test_used": False,
        },
        "negative_controls": {
            "random_season": "season-matched random donors; tests whether nearest-state matching adds information",
            "wind_mismatch": "season-matched donors with most different Arabian background wind; tests wind-regime relevance",
            "persistence": "zero next-day change",
            "climatology": "season-matched donor mean response",
        },
        "experiments": experiments,
        "identifiability_limit": "Observed transitions condition on naturally co-occurring changes and unobserved forcings; they do not identify the causal effect of an imposed local perturbation.",
    }
    path = REPO_ROOT / args.output
    path.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

