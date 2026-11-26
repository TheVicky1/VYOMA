"""Development Mock ClimateEngine (H0 Scaffolding ONLY).

WARNING:
  THIS IS A DEVELOPMENT MOCK ENGINE FOR PLATFORM AND HTTP INTERFACE TESTING.
  IT IS STRICTLY FORBIDDEN FROM BEING USED IN BENCHMARK QUALIFICATION OR AS
  EVIDENCE OF FORECAST ACCURACY. PRODUCTION MUST LOAD VICKY'S REAL CHECKPOINT.
"""

from __future__ import annotations

import logging
from typing import Any
import numpy as np

from contracts.engine import (
    CHANNELS,
    CONTEXT_STEPS,
    GRID_HASH,
    LATITUDES,
    LONGITUDES,
    MAX_STEPS,
    NUM_CHANNELS,
    NUM_LATS,
    NUM_LONS,
    UNITS,
    ClimateEngine,
)

logger = logging.getLogger("monsoon.mock_engine")


class DevMockClimateEngine(ClimateEngine):
    """Deterministic synthetic mock engine for testing HTTP transport and scenarios."""

    def __init__(self, artifact_dir: str = "artifacts/mock") -> None:
        self.artifact_dir = artifact_dir
        self._model_name = "DevMock_ResidualCNN_v0.1"
        self._model_hash = "mock_sha256_00000000000000000000000000000000"
        print("=" * 70)
        print(" [WARNING] DevMockClimateEngine LOADED (TESTING/SCAFFOLDING ONLY)")
        print(" This mock must NEVER be used for scientific qualification or scoring.")
        print("=" * 70)

    def metadata(self) -> dict[str, Any]:
        return {
            "schema_version": "1.0.0",
            "model_name": self._model_name,
            "model_hash": self._model_hash,
            "transform_version": "mock_v1",
            "grid_hash": GRID_HASH,
            "channels": CHANNELS,
            "units": UNITS,
            "latitudes": LATITUDES,
            "longitudes": LONGITUDES,
            "context_steps": CONTEXT_STEPS,
            "max_steps": MAX_STEPS,
            "is_dev_mock": True,
        }

    def rollout(
        self,
        history_physical: np.ndarray,
        phase: list[float],
        steps: int,
        delta_physical: np.ndarray | None = None,
    ) -> np.ndarray:
        """Produce deterministic mock rollout matching exact shapes and physical bounds."""
        assert history_physical.shape == (CONTEXT_STEPS, NUM_CHANNELS, NUM_LATS, NUM_LONS)
        assert len(phase) == 2
        assert 1 <= steps <= MAX_STEPS

        # Base forecast: last observed day plus small realistic continuous progression
        last_day = history_physical[-1].copy()

        # If a perturbation is supplied, apply it exactly once to the initial state
        if delta_physical is not None:
            assert delta_physical.shape == (NUM_CHANNELS, NUM_LATS, NUM_LONS)
            last_day = last_day + delta_physical

        out = np.zeros((steps, NUM_CHANNELS, NUM_LATS, NUM_LONS), dtype=np.float32)

        sin_p, cos_p = phase
        angle_inc = 2.0 * np.pi / 365.0
        cos_a = np.cos(angle_inc)
        sin_a = np.sin(angle_inc)

        current_state = last_day.copy()
        current_perturbation = delta_physical.copy() if delta_physical is not None else None

        for t in range(steps):
            # Advance seasonal phase
            next_sin = sin_p * cos_a + cos_p * sin_a
            next_cos = cos_p * cos_a - sin_p * sin_a
            sin_p, cos_p = next_sin, next_cos

            # Simulate smooth weather dynamics
            current_state[0] += float(0.05 * sin_p)  # t2m variation
            current_state[1] = np.maximum(0.0, current_state[1] * 0.95 + 0.1)  # tp >= 0
            current_state[2] *= 0.98  # u10
            current_state[3] *= 0.98  # v10
            current_state[4] += float(5.0 * cos_p)  # msl
            current_state[5] = np.maximum(5.0, current_state[5] * 0.99)  # tcwv

            # If perturbed, let the delta evolve and propagate outward slightly
            if current_perturbation is not None:
                # Add decaying perturbation to state
                decay = np.exp(-0.15 * t)
                current_state += current_perturbation * decay

            # Enforce physical constraints:
            # tp >= 0.0 mm/day
            current_state[1] = np.maximum(0.0, current_state[1])
            # t2m in reasonable Kelvin bounds
            current_state[0] = np.clip(current_state[0], 200.0, 335.0)

            out[t] = current_state.copy()

        return out


def load_engine(artifact_dir: str = "artifacts/mock", device: str = "cpu") -> DevMockClimateEngine:
    """Convenience factory matching the engine protocol loading signature."""
    return DevMockClimateEngine(artifact_dir=artifact_dir)
