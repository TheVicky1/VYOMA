"""Platform tests for product adapter and scenario orchestration (P01–P07)."""

import unittest
from fastapi.testclient import TestClient

from product_api.app import create_product_app
from tests.platform.fixtures.mock_engine import DevMockClimateEngine


class TestProductApi(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = DevMockClimateEngine()
        self.app = create_product_app(engine=self.engine)
        self.client = TestClient(self.app)

    def test_metadata_endpoint(self) -> None:
        """GET /api/metadata returns coordinates, channels, and presets."""
        resp = self.client.get("/api/metadata")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("grid", data)
        self.assertEqual(data["grid"]["num_lats"], 32)
        self.assertEqual(data["grid"]["num_lons"], 36)
        self.assertIn("channels", data)
        self.assertEqual(len(data["channels"]), 6)
        self.assertIn("presets", data)
        self.assertGreaterEqual(len(data["presets"]), 3)

    def test_demo_input_lifecycle(self) -> None:
        """P02: POST /api/inputs/demo loads demo and automatically runs Prime."""
        resp = self.client.post("/api/inputs/demo")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("context", data)
        self.assertIn("context_hash", data["context"])
        self.assertIn("prime_run", data)
        self.assertEqual(data["prime_run"]["state"], "succeeded")
        self.assertIsNotNone(data["prime_run"]["rollout"])

    def test_create_and_compare_scenarios(self) -> None:
        """P03, P04: Create alternate scenarios and compare against Prime."""
        # 1. Initialize with Demo
        _ = self.client.post("/api/inputs/demo")

        # 2. Add Bay of Bengal warm_ocean scenario
        payload_bay = {
            "scenario_id": "alt_bay",
            "name": "Bay of Bengal Warming",
            "preset_type": "bay_warm_ocean",
        }
        resp_bay = self.client.post("/api/scenarios", json=payload_bay)
        self.assertEqual(resp_bay.status_code, 200)
        data_bay = resp_bay.json()
        self.assertEqual(data_bay["scenario"]["scenario_id"], "alt_bay")
        self.assertEqual(data_bay["run"]["state"], "succeeded")

        # 3. Add Arabian Sea stall scenario
        payload_arabian = {
            "scenario_id": "alt_arabian",
            "name": "Arabian Sea Stall",
            "preset_type": "arabian_monsoon_stall",
        }
        resp_arab = self.client.post("/api/scenarios", json=payload_arabian)
        self.assertEqual(resp_arab.status_code, 200)

        # 4. Compare Bay of Bengal vs Prime
        resp_comp = self.client.post(
            "/api/compare",
            json={"alternate_id": "alt_bay", "prime_id": "prime"},
        )
        self.assertEqual(resp_comp.status_code, 200)
        comp_data = resp_comp.json()
        self.assertIn("channel_stats", comp_data)
        self.assertIn("t2m", comp_data["channel_stats"])
        # Bay warm ocean increases temperature -> max_abs > 0
        self.assertGreater(comp_data["channel_stats"]["t2m"]["max_abs"], 0.0)

    def test_rainfall_impact_endpoint(self) -> None:
        """I01: POST /api/impact/rainfall returns metrics and comparison."""
        # Initialize context and create alternate
        _ = self.client.post("/api/inputs/demo")
        _ = self.client.post(
            "/api/scenarios",
            json={"scenario_id": "alt_bay", "name": "Bay Warming", "preset_type": "bay_warm_ocean"},
        )

        # Impact for Prime
        resp_prime = self.client.post("/api/impact/rainfall", json={"scenario_id": "prime"})
        self.assertEqual(resp_prime.status_code, 200)
        data_p = resp_prime.json()
        self.assertIn("impact", data_p)
        self.assertIn("cumulative_rainfall_mm", data_p["impact"])
        self.assertIn("soil_water_proxy", data_p["impact"])

        # Impact for Alternate with comparison to Prime
        resp_alt = self.client.post(
            "/api/impact/rainfall",
            json={"scenario_id": "alt_bay", "compare_with_prime": True},
        )
        self.assertEqual(resp_alt.status_code, 200)
        data_a = resp_alt.json()
        self.assertIn("comparison", data_a)
        self.assertIsNotNone(data_a["comparison"])
        self.assertIn("percentage_change", data_a["comparison"])

    def test_scenario_export(self) -> None:
        """U07: POST /api/scenarios/export produces bundle with integrity hash."""
        _ = self.client.post("/api/inputs/demo")
        _ = self.client.post(
            "/api/scenarios",
            json={"scenario_id": "alt_bay", "name": "Bay Warming", "preset_type": "bay_warm_ocean"},
        )

        resp = self.client.post("/api/scenarios/export")
        self.assertEqual(resp.status_code, 200)
        bundle = resp.json()
        self.assertIn("bundle_hash", bundle)
        self.assertIn("context", bundle)
        self.assertIn("scenarios", bundle)
        self.assertIn("prime", bundle["scenarios"])
        self.assertIn("alt_bay", bundle["scenarios"])


if __name__ == "__main__":
    unittest.main()
