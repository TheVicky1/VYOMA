"""Scenario orchestration and state management for Monsoon Twin.

Maintains BaseContext, ScenarioConfig, and ScenarioRun lifecycles.
Ensures scenario isolation, revision tracking, bounded execution,
comparison logic, and deterministic replay export/import.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
import hashlib
import json
import logging
import copy
import re
import threading
import uuid
from typing import Any, Optional
import numpy as np

from contracts.engine import (
    GRID_HASH,
    ClimateEngine,
    canonical_context_hash,
    canonical_tensor_hash,
    decode_array, validate_phase, validate_steps, validate_rollout,
)
from scenarios.presets import (
    create_null_preset,
)

logger = logging.getLogger("monsoon.scenarios")


def replay_checksum(value):
    """Hash semantic JSON values independent of 1 versus 1.0 serialization.

    Numeric values normalize to exact IEEE754 hex; booleans remain distinct.
    Zero normalizes signed zero, matching JavaScript JSON round trips.
    """
    def canonical(item):
        if isinstance(item, dict):
            return {k:canonical(v) for k,v in item.items()}
        if isinstance(item, (list,tuple)):
            return [canonical(v) for v in item]
        if type(item) in (int,float):
            number=float(item)
            if not np.isfinite(number):
                raise ValueError("Nonfinite replay number")
            return {"$number": (0.0 if number==0 else number).hex()}
        return item
    return hashlib.sha256(json.dumps(canonical(value),sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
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
            transform_version=self.transform_version,
        )

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("input_history", None)
        d["context_hash"] = self.context_hash
        return d


@dataclass(frozen=True)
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
    context_hash: str = ""
    state: str = "running"  # draft, queued, running, succeeded, failed, stale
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
        self._executing = threading.Lock()
        self.max_runs = 16

    def set_context(
        self,
        history: np.ndarray,
        phase: list[float],
        steps: int = 10,
        source_provenance: str = "custom",
        observed_dates: Optional[list[str]] = None,
    ) -> BaseContext:
        """Initialize or update the active BaseContext."""
        if not isinstance(source_provenance, str) or not 1 <= len(source_provenance) <= 500:
            raise ValueError("Invalid source provenance")
        if observed_dates is not None:
            from datetime import date
            if not isinstance(observed_dates, list) or len(observed_dates) != 3 or any(not isinstance(d, str) for d in observed_dates):
                raise ValueError("Three observed ISO dates required")
            dates = [date.fromisoformat(d) for d in observed_dates]
            if any((dates[i+1]-dates[i]).days != 1 for i in (0, 1)):
                raise ValueError("Observed dates must be consecutive")
            angle = 2*np.pi*dates[-1].timetuple().tm_yday/365
            if not np.allclose(validate_phase(phase), [np.sin(angle), np.cos(angle)], atol=1e-5, rtol=0):
                raise ValueError("Observed dates and seasonal phase disagree")
        history = decode_array(np.asarray(history).tolist(), (3, 6, 32, 36))
        phase = validate_phase(phase)
        steps = validate_steps(steps)
        history.setflags(write=False)
        hist_hash = canonical_tensor_hash(history)
        context = BaseContext(
            schema_version="1.0.0",
            input_history_hash=hist_hash,
            grid_hash=GRID_HASH,
            phase=tuple(phase),
            steps=steps,
            model_hash=self._meta.get("model_hash", "unknown"),
            transform_version=self._meta.get("transform_version", "v1"),
            source_provenance=source_provenance,
            observed_dates=None if observed_dates is None else tuple(observed_dates),
            input_history=history,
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

        if not isinstance(scenario_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", scenario_id) or scenario_id == "prime":
            raise ValueError("Alternate identifier invalid or reserved")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
            raise ValueError("Name must contain 1..100 characters")
        if delta is not None:
            delta = decode_array(np.asarray(delta).tolist(), (6, 32, 36))
            delta.setflags(write=False)
        delta_hash = canonical_tensor_hash(delta) if delta is not None else canonical_tensor_hash(create_null_preset())
        revision = 1
        if scenario_id in self.scenarios:
            current = self.scenarios[scenario_id]
            if current.physical_delta_hash == delta_hash and current.name == name:
                return current
            revision = current.revision + 1
            for run in self.runs.values():
                if run.scenario_id == scenario_id:
                    run.state = "stale"

        # Enforce maximum 4 scenarios (Prime + 3 alternates)
        if scenario_id not in self.scenarios and len(self.scenarios) >= 4:
            raise ValueError("Maximum limit of 4 active scenarios reached (Prime + 3 alternates)")

        config = ScenarioConfig(
            scenario_id=scenario_id,
            name=name,
            base_context_hash=self.active_context.context_hash,
            physical_delta_hash=delta_hash,
            physical_delta=delta,
            intervention_description=description,
            region_geometry=region_geometry,
            revision=revision,
        )
        self.scenarios[scenario_id] = config
        return config

    def execute_scenario(self, scenario_id: str, force: bool = False) -> ScenarioRun:
        """Execute simulation for the given scenario under the active BaseContext."""
        if self.active_context is None or self.active_context.input_history is None:
            raise RuntimeError("No active BaseContext initialized")

        if scenario_id not in self.scenarios:
            raise KeyError(f"Scenario '{scenario_id}' not found")

        if not self._executing.acquire(blocking=False):
            raise ValueError("Context already executing")
        config = self.scenarios[scenario_id]
        context = self.active_context
        # Idempotent execution: a completed unchanged revision is reused.
        cached = self.get_latest_successful_run(scenario_id)
        if cached is not None and not force:
            self._executing.release()
            return cached
        while len(self.runs) >= self.max_runs:
            self.runs.pop(next(iter(self.runs)))
        run_id = str(uuid.uuid4())
        now_str = datetime.now(timezone.utc).isoformat()

        run = ScenarioRun(
            run_id=run_id,
            scenario_id=scenario_id,
            scenario_revision=config.revision,
            state="running",
            context_hash=context.context_hash,
            started_at=now_str,
        )
        self.runs[run_id] = run

        try:
            import time

            t0 = time.perf_counter()
            rollout = self.engine.rollout(
                history_physical=context.input_history.copy(),
                phase=list(context.phase),
                steps=context.steps,
                delta_physical=None if config.physical_delta is None else config.physical_delta.copy(),
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0

            validate_rollout(rollout, context.steps)
            out_hash = canonical_tensor_hash(rollout)
            run.state = "succeeded" if self.active_context is context and self.scenarios.get(scenario_id) is config else "stale"
            run.completed_at = datetime.now(timezone.utc).isoformat()
            run.rollout = rollout.copy()
            run.timing = {"inference_ms": round(elapsed_ms, 3)}
            run.output_hash = out_hash
            logger.info("Executed scenario '%s' (revision %d) in %.2f ms", scenario_id, config.revision, elapsed_ms)
        except Exception:
            run.state = "failed"
            run.completed_at = datetime.now(timezone.utc).isoformat()
            run.error = "Simulation failed; no validated output available"
            logger.exception("Failed execution for scenario '%s'", scenario_id)

        finally:
            self._executing.release()

        return run

    def get_latest_successful_run(self, scenario_id: str) -> Optional[ScenarioRun]:
        """Find the latest active (non-stale) successful run for a scenario."""
        if scenario_id not in self.scenarios:
            return None
        rev = self.scenarios[scenario_id].revision
        for run in reversed(list(self.runs.values())):
            if run.scenario_id == scenario_id and run.scenario_revision == rev and run.context_hash == self.active_context.context_hash:
                return run if run.state == "succeeded" else None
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
        if run_alt.context_hash != run_prime.context_hash or run_alt.rollout.shape != run_prime.rollout.shape:
            raise ValueError("Incompatible comparison contexts")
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
            "export_version": "1.1.0",
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "context": self.active_context.to_dict(),
            "init_states": self.active_context.input_history.tolist(),
            "scenarios": {},
        }

        for s_id, s_cfg in self.scenarios.items():
            run = self.get_latest_successful_run(s_id)
            bundle["scenarios"][s_id] = {
                "config": s_cfg.to_dict(),
                "delta": s_cfg.physical_delta.tolist() if s_cfg.physical_delta is not None else None,
                "latest_run": run.to_dict(include_rollout=True) if run is not None else None,
            }

        # Checksum only, not an authentication signature
        bundle["bundle_hash"] = replay_checksum(bundle)
        return bundle


    def import_bundle(self, bundle):
        """Validate complete replay before mutating this manager; no exported results trusted."""
        if not isinstance(bundle, dict) or bundle.get("export_version") not in ("1.0.0", "1.1.0"):
            raise ValueError("Unsupported replay")
        candidate = copy.deepcopy(bundle)
        checksum = candidate.pop("bundle_hash", None)
        actual = replay_checksum(candidate) if candidate["export_version"] == "1.1.0" else hashlib.sha256(json.dumps(candidate, sort_keys=True).encode()).hexdigest()
        if checksum != actual:
            raise ValueError("Replay checksum mismatch")
        ctx = candidate["context"]
        for key in ("model_hash", "transform_version", "grid_hash"):
            if ctx[key] != self._meta[key]:
                raise ValueError("Replay incompatible with loaded engine")
        temp = ScenarioManager(self.engine)
        temp.set_context(candidate["init_states"], ctx["phase"], ctx["steps"], ctx["source_provenance"], ctx.get("observed_dates"))
        if temp.active_context.context_hash != ctx["context_hash"]:
            raise ValueError("Replay input identity mismatch")
        configs = candidate["scenarios"]
        if not isinstance(configs, dict) or not 1 <= len(configs) <= 4 or "prime" not in configs:
            raise ValueError("Invalid replay scenarios")
        if configs["prime"]["delta"] is not None:
            raise ValueError("Replay cannot perturb Prime")
        for key, record in configs.items():
            if key == "prime":
                continue
            config = record["config"]
            if config.get("scenario_id") != key or type(config.get("revision")) is not int or not 1 <= config["revision"] <= 100000:
                raise ValueError("Invalid replay revision")
            delta = None if record["delta"] is None else decode_array(record["delta"], (6,32,36))
            delta_hash = canonical_tensor_hash(create_null_preset() if delta is None else delta)
            if delta_hash != config["physical_delta_hash"] or config["base_context_hash"] != ctx["context_hash"]:
                raise ValueError("Replay scenario identity mismatch")
            restored = temp.add_or_update_scenario(key, config["name"], delta, config.get("intervention_description", ""), config.get("region_geometry"))
            temp.scenarios[key] = replace(restored, revision=config["revision"])
        self.active_context, self.scenarios, self.runs = temp.active_context, temp.scenarios, {}
        return self.active_context


    def latest_run(self, scenario_id):
        if scenario_id not in self.scenarios:
            raise KeyError("Scenario not found")
        for run in reversed(list(self.runs.values())):
            if run.scenario_id == scenario_id and run.scenario_revision == self.scenarios[scenario_id].revision:
                return run
        return None
