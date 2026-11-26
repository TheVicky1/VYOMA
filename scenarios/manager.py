"""Scenario orchestration and state management for Monsoon Twin.

Maintains BaseContext, ScenarioConfig, and ScenarioRun lifecycles.
Ensures scenario isolation, revision tracking, bounded execution,
comparison logic, and deterministic replay export/import.
"""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import logging
import uuid
from typing import Any, Optional
import numpy as np

from contracts.engine import (
    GRID_HASH,
    ClimateEngine,
    canonical_context_hash,
    canonical_tensor_hash,
)
from scenarios.presets import (
    create_arabian_preset,
    create_bay_preset,
    create_null_preset,
)

logger = logging.getLogger("monsoon.scenarios")


@dataclass
class BaseContext:
    schema_version: str
    input_history_hash: str
    grid_hash: str
    phase: list[float]
    steps: int
    model_hash: str
    transform_version: str
    source_provenance: str
    observed_dates: Optional[list[str]] = None
    input_history: Optional[np.ndarray] = None  # in-memory float32 array [3, 6, 32, 36]

    @property
    def context_hash(self) -> str:
        return canonical_context_hash(
            history_hash=self.input_history_hash,
            phase=self.phase,
            steps=self.steps,
            model_hash=self.model_hash,
            grid_hash=self.grid_hash,
        )

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("input_history", None)
        d["context_hash"] = self.context_hash
        return d


@dataclass
class ScenarioConfig:
    scenario_id: str
    name: str
    base_context_hash: str
    physical_delta_hash: str
    physical_delta: Optional[np.ndarray]  # [6, 32, 36] float32 or None for unperturbed Prime
    region_geometry: Optional[dict[str, Any]] = None
    intervention_description: str = ""
    revision: int = 1

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("physical_delta", None)
        return d


@dataclass
class ScenarioRun:
    run_id: str
    scenario_id: str
    scenario_revision: int
    state: str  # draft, queued, running, succeeded, failed, stale
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    error: Optional[str] = None
    rollout: Optional[np.ndarray] = None  # [steps, 6, 32, 36] float32
    timing: dict[str, float] = field(default_factory=dict)
    output_hash: Optional[str] = None

    def to_dict(self, include_rollout: bool = True) -> dict[str, Any]:
        d = asdict(self)
        if not include_rollout or self.rollout is None:
            d["rollout"] = None
        else:
            d["rollout"] = self.rollout.tolist()
        return d


class ScenarioManager:
    """Orchestrates independent scenarios, execution, comparisons, and export."""

    def __init__(self, engine: ClimateEngine) -> None:
        self.engine = engine
        self._meta = engine.metadata()
        self.active_context: Optional[BaseContext] = None
        self.scenarios: dict[str, ScenarioConfig] = {}
        self.runs: dict[str, ScenarioRun] = {}

    def set_context(
        self,
        history: np.ndarray,
        phase: list[float],
        steps: int = 10,
        source_provenance: str = "custom",
        observed_dates: Optional[list[str]] = None,
    ) -> BaseContext:
        """Initialize or update the active BaseContext."""
        hist_hash = canonical_tensor_hash(history)
        context = BaseContext(
            schema_version="1.0.0",
            input_history_hash=hist_hash,
            grid_hash=GRID_HASH,
            phase=phase,
            steps=steps,
            model_hash=self._meta.get("model_hash", "unknown"),
            transform_version=self._meta.get("transform_version", "v1"),
            source_provenance=source_provenance,
            observed_dates=observed_dates,
            input_history=history.copy(),
        )
        self.active_context = context

        # Reset/initialize standard Prime scenario (unperturbed)
        self.scenarios.clear()
        self.runs.clear()

        prime_delta = create_null_preset()
        prime_hash = canonical_tensor_hash(prime_delta)
        prime_config = ScenarioConfig(
            scenario_id="prime",
            name="Prime (Unperturbed)",
            base_context_hash=context.context_hash,
            physical_delta_hash=prime_hash,
            physical_delta=None,  # None means unperturbed
            intervention_description="Baseline physical forecast with no added intervention.",
            revision=1,
        )
        self.scenarios["prime"] = prime_config
        return context

    def add_or_update_scenario(
        self,
        scenario_id: str,
        name: str,
        delta: Optional[np.ndarray],
        description: str = "",
        region_geometry: Optional[dict[str, Any]] = None,
    ) -> ScenarioConfig:
        """Register or update an alternate scenario."""
        if self.active_context is None:
            raise RuntimeError("No active BaseContext initialized. Call set_context first.")

        delta_hash = canonical_tensor_hash(delta) if delta is not None else canonical_tensor_hash(create_null_preset())

        if scenario_id in self.scenarios:
            curr = self.scenarios[scenario_id]
            curr.name = name
            curr.physical_delta = delta.copy() if delta is not None else None
            curr.physical_delta_hash = delta_hash
            curr.intervention_description = description
            curr.region_geometry = region_geometry
            curr.revision += 1
            # Invalidate previous runs
            for run in self.runs.values():
                if run.scenario_id == scenario_id:
                    run.state = "stale"
            return curr

        # Enforce maximum 4 scenarios (Prime + 3 alternates)
        if len(self.scenarios) >= 4:
            raise ValueError("Maximum limit of 4 active scenarios reached (Prime + 3 alternates)")

        config = ScenarioConfig(
            scenario_id=scenario_id,
            name=name,
            base_context_hash=self.active_context.context_hash,
            physical_delta_hash=delta_hash,
            physical_delta=delta.copy() if delta is not None else None,
            intervention_description=description,
            region_geometry=region_geometry,
            revision=1,
        )
        self.scenarios[scenario_id] = config
        return config

    def execute_scenario(self, scenario_id: str) -> ScenarioRun:
        """Execute simulation for the given scenario under the active BaseContext."""
        if self.active_context is None or self.active_context.input_history is None:
            raise RuntimeError("No active BaseContext initialized")

        if scenario_id not in self.scenarios:
            raise KeyError(f"Scenario '{scenario_id}' not found")

        config = self.scenarios[scenario_id]
        run_id = str(uuid.uuid4())
        now_str = datetime.now(timezone.utc).isoformat()

        run = ScenarioRun(
            run_id=run_id,
            scenario_id=scenario_id,
            scenario_revision=config.revision,
            state="running",
            started_at=now_str,
        )
        self.runs[run_id] = run

        try:
            import time

            t0 = time.perf_counter()
            rollout = self.engine.rollout(
                history_physical=self.active_context.input_history,
                phase=self.active_context.phase,
                steps=self.active_context.steps,
                delta_physical=config.physical_delta,
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0

            out_hash = canonical_tensor_hash(rollout)
            run.state = "succeeded"
            run.completed_at = datetime.now(timezone.utc).isoformat()
            run.rollout = rollout.copy()
            run.timing = {"inference_ms": round(elapsed_ms, 3)}
            run.output_hash = out_hash
            logger.info("Executed scenario '%s' (revision %d) in %.2f ms", scenario_id, config.revision, elapsed_ms)
        except Exception as e:
            run.state = "failed"
            run.completed_at = datetime.now(timezone.utc).isoformat()
            run.error = str(e)
            logger.exception("Failed execution for scenario '%s'", scenario_id)

        return run

    def get_latest_successful_run(self, scenario_id: str) -> Optional[ScenarioRun]:
        """Find the latest active (non-stale) successful run for a scenario."""
        if scenario_id not in self.scenarios:
            return None
        rev = self.scenarios[scenario_id].revision
        for run in reversed(list(self.runs.values())):
            if run.scenario_id == scenario_id and run.scenario_revision == rev and run.state == "succeeded":
                return run
        return None

    def compare_scenarios(self, alternate_id: str, prime_id: str = "prime") -> dict[str, Any]:
        """Compute alternate minus prime difference under matching BaseContext."""
        run_alt = self.get_latest_successful_run(alternate_id)
        run_prime = self.get_latest_successful_run(prime_id)

        if run_alt is None:
            raise ValueError(f"No completed run found for alternate scenario '{alternate_id}'")
        if run_prime is None:
            raise ValueError(f"No completed run found for prime scenario '{prime_id}'")

        assert run_alt.rollout is not None and run_prime.rollout is not None
        diff = run_alt.rollout - run_prime.rollout  # [steps, 6, 32, 36]

        # Calculate difference summary statistics per channel
        # channels: ["t2m", "tp", "u10", "v10", "msl", "tcwv"]
        channel_names = ["t2m", "tp", "u10", "v10", "msl", "tcwv"]
        stats = {}
        for c_idx, name in enumerate(channel_names):
            c_diff = diff[:, c_idx, :, :]
            stats[name] = {
                "min": float(c_diff.min()),
                "max": float(c_diff.max()),
                "mean": float(c_diff.mean()),
                "std": float(c_diff.std()),
                "max_abs": float(np.abs(c_diff).max()),
            }

        return {
            "alternate_id": alternate_id,
            "prime_id": prime_id,
            "steps": int(diff.shape[0]),
            "channel_stats": stats,
            "difference_rollout": diff.tolist(),
        }

    def export_scenario_bundle(self) -> dict[str, Any]:
        """Export complete state for deterministic replay."""
        if self.active_context is None:
            raise RuntimeError("No active context to export")

        bundle: dict[str, Any] = {
            "export_version": "1.0.0",
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "context": self.active_context.to_dict(),
            "scenarios": {},
        }

        for s_id, s_cfg in self.scenarios.items():
            run = self.get_latest_successful_run(s_id)
            bundle["scenarios"][s_id] = {
                "config": s_cfg.to_dict(),
                "delta": s_cfg.physical_delta.tolist() if s_cfg.physical_delta is not None else None,
                "latest_run": run.to_dict(include_rollout=True) if run is not None else None,
            }

        # Sign bundle with SHA-256 integrity hash
        raw_repr = json.dumps(bundle, sort_keys=True).encode("utf-8")
        bundle["bundle_hash"] = hashlib.sha256(raw_repr).hexdigest()
        return bundle
