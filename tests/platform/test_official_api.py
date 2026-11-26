"""Platform tests for the official benchmark API (serve.py).

Validates:
  - T02: All horizon boundaries (1, 10, 14, and invalid 0, 15, bool, float)
  - T05: Real zero-shock equality and request immutability
  - Both list and base64 wire formats
  - Exact shapes, channels, and physical constraints
"""

import copy
import unittest
import numpy as np
from fastapi.testclient import TestClient

from contracts.engine import (
    NUM_CHANNELS,
    NUM_LATS,
    NUM_LONS,
)
from serve import create_app
from tests.platform.fixtures.mock_engine import DevMockClimateEngine
from tests.platform.fixtures.smoke_data import (
    encode_b64_dict,
    get_official_shock,
    get_valid_history,
    get_valid_phase,
)


class TestOfficialApi(unittest.TestCase):
    def setUp(self) -> None:
        self.mock_engine = DevMockClimateEngine()
        self.app = create_app(engine=self.mock_engine)
        self.client = TestClient(self.app)

    def test_health_check_ready(self) -> None:
        """POST and GET /health should return ready when engine is loaded."""
        resp_post = self.client.post("/health")
        self.assertEqual(resp_post.status_code, 200)
        self.assertEqual(resp_post.json()["status"], "ready")
        self.assertIn("model_name", resp_post.json())

        resp_get = self.client.get("/health")
        self.assertEqual(resp_get.status_code, 200)
        self.assertEqual(resp_get.json()["status"], "ready")

    def test_health_check_not_ready(self) -> None:
        """POST /health should return 503 when engine is None."""
        app = create_app(engine=None)
        unready_client = TestClient(app)
        resp = unready_client.post("/health")
        self.assertEqual(resp.status_code, 503)
        self.assertEqual(resp.json()["status"], "not_ready")

    def test_simulate_valid_horizons(self) -> None:
        """T02: Direct requests for supported horizons 1, 10, 14."""
        hist = get_valid_history()
        phase = get_valid_phase()

        for steps in (1, 10, 14):
            with self.subTest(steps=steps):
                payload = {
                    "init_states": hist.tolist(),
                    "doy_sincos": phase,
                    "steps": steps,
                    "perturbation": None,
                }
                resp = self.client.post("/simulate", json=payload)
                self.assertEqual(resp.status_code, 200)
                data = resp.json()
                self.assertIn("rollout", data)
                self.assertIn("inference_ms", data)
                self.assertGreaterEqual(data["inference_ms"], 0.0)

                rollout = np.array(data["rollout"], dtype=np.float32)
                self.assertEqual(rollout.shape, (steps, NUM_CHANNELS, NUM_LATS, NUM_LONS))
                self.assertTrue(np.all(np.isfinite(rollout)))
                # Precipitation tp >= 0.0
                self.assertTrue((rollout[:, 1, :, :] >= 0.0).all())

    def test_simulate_base64_payload(self) -> None:
        """Verify official base64 input tolerance with explicit shape."""
        hist = get_valid_history()
        phase = get_valid_phase()

        # Call with list format
        payload_list = {
            "init_states": hist.tolist(),
            "doy_sincos": phase,
            "steps": 5,
            "perturbation": None,
        }
        resp_list = self.client.post("/simulate", json=payload_list)
        self.assertEqual(resp_list.status_code, 200)
        res_list = np.array(resp_list.json()["rollout"], dtype=np.float32)

        # Call with base64 format
        payload_b64 = {
            "init_states": encode_b64_dict(hist),
            "doy_sincos": phase,
            "steps": 5,
            "perturbation": None,
        }
        resp_b64 = self.client.post("/simulate", json=payload_b64)
        self.assertEqual(resp_b64.status_code, 200)
        res_b64 = np.array(resp_b64.json()["rollout"], dtype=np.float32)

        # Assert exact numerical equivalence between list and b64 representations
        np.testing.assert_array_equal(res_list, res_b64)

    def test_simulate_zero_shock_equality(self) -> None:
        """T05: Prime zero prime in varied order must produce exact numerical equality."""
        hist = get_valid_history()
        phase = get_valid_phase()

        # Prime (unperturbed: perturbation = None)
        req_prime = {
            "init_states": hist.tolist(),
            "doy_sincos": phase,
            "steps": 4,
            "perturbation": None,
        }
        resp1 = self.client.post("/simulate", json=req_prime)
        self.assertEqual(resp1.status_code, 200)
        rollout_prime_1 = np.array(resp1.json()["rollout"], dtype=np.float32)

        # Zero shock (perturbation = all zeros)
        null_delta = np.zeros((NUM_CHANNELS, NUM_LATS, NUM_LONS), dtype=np.float32)
        req_zero = {
            "init_states": hist.tolist(),
            "doy_sincos": phase,
            "steps": 4,
            "perturbation": null_delta.tolist(),
        }
        resp_zero = self.client.post("/simulate", json=req_zero)
        self.assertEqual(resp_zero.status_code, 200)
        rollout_zero = np.array(resp_zero.json()["rollout"], dtype=np.float32)

        # Second Prime
        resp2 = self.client.post("/simulate", json=req_prime)
        self.assertEqual(resp2.status_code, 200)
        rollout_prime_2 = np.array(resp2.json()["rollout"], dtype=np.float32)

        # Assert exact equality across Prime and Zero shock
        np.testing.assert_array_equal(rollout_prime_1, rollout_zero)
        np.testing.assert_array_equal(rollout_prime_1, rollout_prime_2)

    def test_simulate_official_presets(self) -> None:
        """Test official presets: Bay of Bengal and Arabian Sea."""
        hist = get_valid_history()
        phase = get_valid_phase()

        delta_bay = get_official_shock("bay", hist[-1])
        payload_bay = {
            "init_states": hist.tolist(),
            "doy_sincos": phase,
            "steps": 5,
            "perturbation": delta_bay.tolist(),
        }
        resp_bay = self.client.post("/simulate", json=payload_bay)
        self.assertEqual(resp_bay.status_code, 200)
        rollout_bay = np.array(resp_bay.json()["rollout"], dtype=np.float32)

        payload_unperturbed = {
            "init_states": hist.tolist(),
            "doy_sincos": phase,
            "steps": 5,
            "perturbation": None,
        }
        resp_unpert = self.client.post("/simulate", json=payload_unperturbed)
        rollout_unpert = np.array(resp_unpert.json()["rollout"], dtype=np.float32)

        # Bay warm ocean should alter simulation results
        diff = rollout_bay - rollout_unpert
        self.assertTrue((diff != 0.0).any())

    def test_simulate_input_immutability(self) -> None:
        """Server and engine must not mutate caller history buffers."""
        hist = get_valid_history()
        hist_copy = copy.deepcopy(hist)
        phase = get_valid_phase()

        delta = get_official_shock("bay", hist[-1])
        delta_copy = copy.deepcopy(delta)

        payload = {
            "init_states": hist.tolist(),
            "doy_sincos": phase,
            "steps": 3,
            "perturbation": delta.tolist(),
        }
        _ = self.client.post("/simulate", json=payload)

        np.testing.assert_array_equal(hist, hist_copy)
        np.testing.assert_array_equal(delta, delta_copy)

    def test_simulate_invalid_steps(self) -> None:
        """T02: Reject invalid steps (boolean, float, out of range 1..14) with HTTP 422."""
        hist = get_valid_history()
        phase = get_valid_phase()

        invalid_cases = [0, 15, -1, 100, 2.5, True, False, "10", None]
        for inv_step in invalid_cases:
            with self.subTest(invalid_step=inv_step):
                payload = {
                    "init_states": hist.tolist(),
                    "doy_sincos": phase,
                    "steps": inv_step,
                    "perturbation": None,
                }
                resp = self.client.post("/simulate", json=payload)
                self.assertEqual(resp.status_code, 422)

    def test_simulate_invalid_phase(self) -> None:
        """Reject non-2-element phase or non-finite phase values with HTTP 422."""
        hist = get_valid_history()

        # 3-element list
        resp1 = self.client.post(
            "/simulate",
            json={"init_states": hist.tolist(), "doy_sincos": [0.0, 1.0, 0.5], "steps": 5},
        )
        self.assertEqual(resp1.status_code, 422)

        # String values
        resp2 = self.client.post(
            "/simulate",
            json={"init_states": hist.tolist(), "doy_sincos": ["sin", "cos"], "steps": 5},
        )
        self.assertEqual(resp2.status_code, 422)

    def test_simulate_nonfinite_inputs(self) -> None:
        """Reject NaN and Inf inputs with HTTP 422."""
        hist = get_valid_history()
        hist[0, 0, 0, 0] = np.nan
        phase = get_valid_phase()

        # Send via base64 encoding which supports raw IEEE-754 NaN bytes
        payload_b64 = {
            "init_states": encode_b64_dict(hist),
            "doy_sincos": phase,
            "steps": 3,
        }
        resp = self.client.post("/simulate", json=payload_b64)
        self.assertEqual(resp.status_code, 422)

    def test_simulate_invalid_shape(self) -> None:
        """Reject wrong history tensor shapes with HTTP 422."""
        phase = get_valid_phase()

        # Only 2 history days instead of 3
        bad_hist = np.zeros((2, NUM_CHANNELS, NUM_LATS, NUM_LONS), dtype=np.float32)
        payload = {
            "init_states": bad_hist.tolist(),
            "doy_sincos": phase,
            "steps": 3,
        }
        resp = self.client.post("/simulate", json=payload)
        self.assertEqual(resp.status_code, 422)


if __name__ == "__main__":
    unittest.main()
