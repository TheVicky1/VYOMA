"""Tests for regional rainfall impact and soil-water proxy calculations (I01, I02, I03)."""

import unittest
import numpy as np

from contracts.engine import (
    NUM_CHANNELS,
    NUM_LATS,
    NUM_LONS,
)
from impacts.rainfall import (
    BENCHMARK_RAIN_THRESHOLD_MM,
    calculate_regional_rainfall_impact,
    compare_rainfall_impacts,
    compute_latitude_weights,
    create_region_mask,
    simulate_soil_water_proxy,
)


class TestRainfallImpacts(unittest.TestCase):
    def test_latitude_weights_poleward_decrease(self) -> None:
        """Verify cosine latitude weighting decreases poleward."""
        weights = compute_latitude_weights()
        self.assertEqual(len(weights), NUM_LATS)
        # Latitudes increase south to north: index 0 (6.5 N) to index 31 (37.5 N)
        # cos(6.5 deg) > cos(37.5 deg)
        self.assertGreater(weights[0], weights[-1])
        self.assertTrue((weights > 0.0).all())

    def test_uniform_rainfall_analytic_match(self) -> None:
        """On a uniform rainfall field, weighted mean should equal uniform value."""
        steps = 5
        rollout = np.zeros((steps, NUM_CHANNELS, NUM_LATS, NUM_LONS), dtype=np.float32)
        # Set uniform 12.0 mm/day
        rollout[:, 1, :, :] = 12.0
        # Set uniform 300.0 K
        rollout[:, 0, :, :] = 300.0

        mask = create_region_mask(lat_min=10.0, lat_max=20.0, lon_min=70.0, lon_max=85.0)
        res = calculate_regional_rainfall_impact(rollout, region_mask=mask)

        # Daily mean rain should equal exactly 12.0 mm/day
        for r in res["timeseries"]["daily_mean_rainfall_mm_day"]:
            self.assertAlmostEqual(r, 12.0, places=2)

        # Cumulative rainfall for 5 days: 5 * 12.0 = 60.0 mm
        self.assertAlmostEqual(res["cumulative_rainfall_mm"], 60.0, places=1)
        # Max daily: 12.0 mm
        self.assertAlmostEqual(res["max_daily_rainfall_mm"], 12.0, places=1)
        # Strict > 10 mm benchmark days: all 5 days
        self.assertEqual(res["benchmark_heavy_days"], 5)
        self.assertEqual(res["dry_days"], 0)

        # Temperature in Celsius: 300.0 - 273.15 = 26.85 C
        for t_c in res["timeseries"]["daily_mean_t2m_celsius"]:
            self.assertAlmostEqual(t_c, 26.85, places=1)

    def test_empty_region_raises_error(self) -> None:
        """An empty region mask must raise explicit ValueError, not divide by zero."""
        rollout = np.zeros((3, NUM_CHANNELS, NUM_LATS, NUM_LONS), dtype=np.float32)
        empty_mask = np.zeros((NUM_LATS, NUM_LONS), dtype=np.float32)
        with self.assertRaises(ValueError):
            calculate_regional_rainfall_impact(rollout, region_mask=empty_mask)

    def test_compare_rainfall_impacts(self) -> None:
        """Verify delta calculation between prime and alternate impacts."""
        steps = 4
        # Prime: 5 mm/day
        rollout_p = np.zeros((steps, NUM_CHANNELS, NUM_LATS, NUM_LONS), dtype=np.float32)
        rollout_p[:, 1, :, :] = 5.0
        impact_p = calculate_regional_rainfall_impact(rollout_p)

        # Alternate: 15 mm/day
        rollout_a = np.zeros((steps, NUM_CHANNELS, NUM_LATS, NUM_LONS), dtype=np.float32)
        rollout_a[:, 1, :, :] = 15.0
        impact_a = calculate_regional_rainfall_impact(rollout_a)

        comparison = compare_rainfall_impacts(impact_p, impact_a)

        # Delta cumulative = (15 * 4) - (5 * 4) = 60 - 20 = 40 mm
        self.assertAlmostEqual(comparison["delta_cumulative_mm"], 40.0, places=1)
        # Percentage change = (40 / 20) * 100 = 200.0 %
        self.assertAlmostEqual(comparison["percentage_change"], 200.0, places=1)
        # Daily diffs: 10 mm/day
        for d in comparison["daily_differences_mm_day"]:
            self.assertAlmostEqual(d, 10.0, places=2)

    def test_soil_water_proxy_mass_balance(self) -> None:
        """I03: Soil water proxy mass accounting and capacity clipping."""
        # Scenario: initial 50mm, capacity 100mm, ET 5mm/day, 2 days of 40mm rain, then 2 dry days (0mm)
        rain_series = [40.0, 40.0, 0.0, 0.0]
        res = simulate_soil_water_proxy(
            daily_rain_mm=rain_series,
            capacity_mm=100.0,
            initial_moisture_mm=50.0,
            daily_et_mm=5.0,
        )

        moisture = res["soil_moisture_series_mm"]
        drainage = res["drainage_series_mm"]

        # Day 0: start at 50mm
        self.assertEqual(moisture[0], 50.0)
        # Day 1: 50 + 40 - 5 = 85mm, drainage = 0
        self.assertEqual(moisture[1], 85.0)
        self.assertEqual(drainage[0], 0.0)
        # Day 2: 85 + 40 - 5 = 120mm -> clipped to 100mm, drainage = 20mm
        self.assertEqual(moisture[2], 100.0)
        self.assertEqual(drainage[1], 20.0)
        # Day 3: 100 + 0 - 5 = 95mm, drainage = 0
        self.assertEqual(moisture[3], 95.0)
        self.assertEqual(drainage[2], 0.0)
        # Day 4: 95 + 0 - 5 = 90mm, drainage = 0
        self.assertEqual(moisture[4], 90.0)
        self.assertEqual(drainage[3], 0.0)


if __name__ == "__main__":
    unittest.main()
