"""Monsoon Twin — Regional Rainfall Impact Explorer (I01, I02, I03).

Provides:
- Area-weighted cosine-latitude regional aggregation
- Daily regional mean, cumulative rainfall, event thresholds (>10mm benchmark)
- Selected-cell distribution and grid event fractions
- Prime vs Alternate impact comparisons
- Daily temperature exposure (mean t2m, explicitly disclosed as not heatwave max)
- Transparent soil-water proxy model with documented assumptions
"""

from __future__ import annotations

from typing import Any, Optional
import numpy as np

from contracts.engine import (
    LATITUDES,
    NUM_LATS,
    NUM_LONS,
)

# Benchmark heavy precipitation threshold (mm/day)
BENCHMARK_RAIN_THRESHOLD_MM: float = 10.0
# Standard dry day threshold (mm/day)
DRY_DAY_THRESHOLD_MM: float = 1.0


def compute_latitude_weights() -> np.ndarray:
    """Compute cosine-latitude weights for each row on the 32-latitude grid.

    Returns:
        np.ndarray: shape (32,), values cos(radians(lat))
    """
    lats_rad = np.radians(np.array(LATITUDES, dtype=np.float64))
    return np.cos(lats_rad)


LAT_WEIGHTS: np.ndarray = compute_latitude_weights()


def create_region_mask(
    lat_min: float = 8.0,
    lat_max: float = 28.0,
    lon_min: float = 68.0,
    lon_max: float = 90.0,
) -> np.ndarray:
    """Generate a rectangular inclusion mask [32, 36] over coordinate bounds."""
    mask = np.zeros((NUM_LATS, NUM_LONS), dtype=np.float32)
    for i, lat in enumerate(LATITUDES):
        if lat_min - 1e-4 <= lat <= lat_max + 1e-4:
            for j, lon in enumerate(range(NUM_LONS)):
                lon_deg = 65.5 + j
                if lon_min - 1e-4 <= lon_deg <= lon_max + 1e-4:
                    mask[i, j] = 1.0
    return mask


def calculate_regional_rainfall_impact(
    rollout: np.ndarray,
    region_mask: Optional[np.ndarray] = None,
    user_heavy_threshold: float = 25.0,
) -> dict[str, Any]:
    """Calculate comprehensive regional rainfall indicators from rollout.

    Args:
        rollout: [steps, 6, 32, 36] float32 simulation array
        region_mask: [32, 36] float array with inclusion fractions in [0, 1]
        user_heavy_threshold: Optional user-defined heavy rain threshold (mm/day)

    Returns:
        dict containing metrics, daily timeseries, and disclosures.
    """
    rollout = np.asarray(rollout, dtype=np.float64)
    if rollout.ndim != 4 or rollout.shape[1:] != (6,32,36) or not 1 <= len(rollout) <= 14 or not np.isfinite(rollout).all() or np.any(rollout[:,1] < 0):
        raise ValueError("Invalid finite physical rollout")
    if isinstance(user_heavy_threshold, bool) or not np.isfinite(user_heavy_threshold) or user_heavy_threshold < 0:
        raise ValueError("Invalid rainfall threshold")
    steps = rollout.shape[0]

    # Precipitation: channel index 1 (mm/day)
    tp_series = rollout[:, 1, :, :].copy()
    # Temperature: channel index 0 (K)
    t2m_series = rollout[:, 0, :, :].copy()

    if region_mask is None:
        # Default: All grid cells included equally
        region_mask = np.ones((NUM_LATS, NUM_LONS), dtype=np.float32)
    else:
        region_mask = np.asarray(region_mask, dtype=np.float64)
        if region_mask.shape != (NUM_LATS, NUM_LONS) or not np.isfinite(region_mask).all() or np.any(region_mask < 0) or np.any(region_mask > 1):
            raise ValueError("Region mask must contain finite inclusion fractions 0..1")

    # 2D latitude weights expanded to (32, 36)
    w_2d = LAT_WEIGHTS[:, np.newaxis] * region_mask
    total_weight = float(w_2d.sum())

    if total_weight <= 1e-7:
        raise ValueError("Empty region or zero total area weight in selected mask")

    daily_mean_rain: list[float] = []
    daily_mean_t2m_c: list[float] = []
    daily_cell_min: list[float] = []
    daily_cell_max: list[float] = []
    daily_cell_p90: list[float] = []
    daily_benchmark_fraction: list[float] = []
    daily_user_fraction: list[float] = []

    active_indices = np.where(region_mask > 0)
    has_active_cells = len(active_indices[0]) > 0

    for t in range(steps):
        tp_t = tp_series[t]
        t2m_t = t2m_series[t]

        # Area-weighted daily mean
        w_mean_rain = float((tp_t * w_2d).sum() / total_weight)
        w_mean_t2m = float((t2m_t * w_2d).sum() / total_weight)

        daily_mean_rain.append(w_mean_rain)
        daily_mean_t2m_c.append(round(w_mean_t2m - 273.15, 2))

        # Selected cell distribution
        if has_active_cells:
            cell_vals = tp_t[active_indices]
            daily_cell_min.append(round(float(cell_vals.min()), 3))
            daily_cell_max.append(round(float(cell_vals.max()), 3))
            daily_cell_p90.append(round(float(np.percentile(cell_vals, 90)), 3))

            # Fraction of active cells exceeding thresholds
            frac_bench = float((cell_vals > BENCHMARK_RAIN_THRESHOLD_MM).mean())
            frac_user = float((cell_vals > user_heavy_threshold).mean())
            daily_benchmark_fraction.append(round(frac_bench, 3))
            daily_user_fraction.append(round(frac_user, 3))
        else:
            daily_cell_min.append(0.0)
            daily_cell_max.append(0.0)
            daily_cell_p90.append(0.0)
            daily_benchmark_fraction.append(0.0)
            daily_user_fraction.append(0.0)

    # Cumulative rainfall accumulation (sum over days in mm)
    cumulative_mm = float(sum(daily_mean_rain))
    max_daily_mm = float(max(daily_mean_rain))

    # Event counts
    benchmark_heavy_days = sum(1 for r in daily_mean_rain if r > BENCHMARK_RAIN_THRESHOLD_MM)
    user_heavy_days = sum(1 for r in daily_mean_rain if r > user_heavy_threshold)
    dry_days = sum(1 for r in daily_mean_rain if r < DRY_DAY_THRESHOLD_MM)

    def longest(values):
        current=best=0
        for value in values:
            current=current+1 if value else 0
            best=max(best,current)
        return best

    return {
        "longest_low_rain_streak_days":longest([x<DRY_DAY_THRESHOLD_MM for x in daily_mean_rain]),
        "longest_heavy_rain_streak_days":longest([x>BENCHMARK_RAIN_THRESHOLD_MM for x in daily_mean_rain]),
        "daily_mean_temperature_above_35C_days":sum(x>35 for x in daily_mean_t2m_c),
        "temperature_exposure_disclaimer":"Regional daily-mean temperature threshold35C; not an official heatwave classification",
        "steps": steps,
        "total_area_weight": round(total_weight, 4),
        "cumulative_rainfall_mm": cumulative_mm,
        "max_daily_rainfall_mm": max_daily_mm,
        "benchmark_heavy_days": benchmark_heavy_days,
        "user_heavy_days": user_heavy_days,
        "dry_days": dry_days,
        "thresholds": {
            "benchmark_event_mm_day": BENCHMARK_RAIN_THRESHOLD_MM,
            "user_heavy_event_mm_day": user_heavy_threshold,
            "dry_day_mm_day": DRY_DAY_THRESHOLD_MM,
        },
        "timeseries": {
            "daily_mean_rainfall_mm_day": daily_mean_rain,
            "daily_mean_t2m_celsius": daily_mean_t2m_c,
            "cell_min_mm_day": daily_cell_min,
            "cell_max_mm_day": daily_cell_max,
            "cell_p90_mm_day": daily_cell_p90,
            "fraction_cells_exceeding_benchmark": daily_benchmark_fraction,
            "fraction_cells_exceeding_user": daily_user_fraction,
        },
        "disclosures": {
            "area_weighting": "Cosine latitude times inclusion fraction; cell exceedance fractions count all cells with positive inclusion equally",
            "temperature_note": "Daily mean 2m temperature; NOT official maximum heatwave index",
            "resolution": "Coarse 1-degree resolution; cell means, not point station extremes",
        },
    }


def compare_rainfall_impacts(
    prime_impact: dict[str, Any],
    alt_impact: dict[str, Any],
) -> dict[str, Any]:
    """Compute difference indicators between alternate and prime rainfall impacts."""
    p_cum = prime_impact["cumulative_rainfall_mm"]
    a_cum = alt_impact["cumulative_rainfall_mm"]
    diff_cum = a_cum - p_cum
    pct_change = None if p_cum == 0 else diff_cum / p_cum * 100.0

    p_daily = prime_impact["timeseries"]["daily_mean_rainfall_mm_day"]
    a_daily = alt_impact["timeseries"]["daily_mean_rainfall_mm_day"]
    if len(a_daily) != len(p_daily):
        raise ValueError("Impact horizons differ")
    diff_daily = [a-p for a,p in zip(a_daily,p_daily)]

    return {
        "prime_cumulative_mm": p_cum,
        "alternate_cumulative_mm": a_cum,
        "delta_cumulative_mm": diff_cum,
        "percentage_change": pct_change,
        "percentage_change_reason": "zero baseline" if p_cum == 0 else None,
        "delta_heavy_days": alt_impact["benchmark_heavy_days"] - prime_impact["benchmark_heavy_days"],
        "delta_dry_days": alt_impact["dry_days"] - prime_impact["dry_days"],
        "daily_differences_mm_day": diff_daily,
    }


def simulate_soil_water_proxy(
    daily_rain_mm: list[float],
    capacity_mm: float = 150.0,
    initial_moisture_mm: float = 50.0,
    daily_et_mm: float = 4.0,
) -> dict[str, Any]:
    """Simulate transparent 1-layer soil moisture bucket proxy (I03).

    Formula:
        S[t+1] = clip(S[t] + Rain[t] - ET[t] - Drainage[t], 0, Capacity)

    Assumptions are explicitly exposed and transparent.
    """
    params = [capacity_mm, initial_moisture_mm, daily_et_mm, *daily_rain_mm]
    if any(isinstance(v, bool) or not np.isfinite(v) or v < 0 for v in params) or capacity_mm <= 0 or initial_moisture_mm > capacity_mm:
        raise ValueError("Invalid soil water parameters")
    storage = initial_moisture_mm
    history_storage: list[float] = [round(storage, 2)]
    drainage_series: list[float] = []

    for r in daily_rain_mm:
        # Potential storage before drainage
        pot = storage + r - daily_et_mm
        if pot > capacity_mm:
            drainage = pot - capacity_mm
            storage = capacity_mm
        elif pot < 0.0:
            drainage = 0.0
            storage = 0.0
        else:
            drainage = 0.0
            storage = pot
        history_storage.append(round(storage, 2))
        drainage_series.append(round(drainage, 2))

    return {
        "model": "Single-layer water bucket proxy (I03)",
        "assumptions": {
            "capacity_mm": capacity_mm,
            "initial_moisture_mm": initial_moisture_mm,
            "daily_et_mm": daily_et_mm,
            "agronomic_disclaimer": "Simplified proxy model for illustrative stress exploration; not agronomic ground truth.",
        },
        "soil_moisture_series_mm": history_storage,
        "drainage_series_mm": drainage_series,
        "final_moisture_mm": round(storage, 2),
    }
