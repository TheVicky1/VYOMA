"""Typed validation errors and input/output contract guards for the scientific engine."""

from __future__ import annotations

import numpy as np

from inference.transforms import T2M_INDEX, T2M_MAX_K, T2M_MIN_K, TCWV_INDEX, TP_INDEX

EXPECTED_HISTORY_SHAPE = (3, 6, 32, 36)
EXPECTED_DELTA_SHAPE = (6, 32, 36)
EXPECTED_PHASE_SHAPE = (2,)
MAX_STEPS = 14


class ScientificInputError(ValueError):
    """Raised when caller inputs violate the engine tensor or horizon contract."""


class ArtifactLoadError(RuntimeError):
    """Raised when model artifacts, manifest, or hashes are missing or incompatible."""


class PhysicalStabilityError(RuntimeError):
    """Raised when model rollout produces non-finite or physically invalid values."""


def validate_steps(steps: int) -> int:
    """Validate integer forecast horizon in [1, 14] (rejecting bool and floats)."""
    if isinstance(steps, bool) or not isinstance(steps, (int, np.integer)):
        raise ScientificInputError(f"steps must be an integer, got {type(steps).__name__}")
    steps_int = int(steps)
    if steps_int < 1 or steps_int > MAX_STEPS:
        raise ScientificInputError(f"steps must be in [1, {MAX_STEPS}], got {steps_int}")
    return steps_int


def validate_phase(phase: object) -> np.ndarray:
    """Validate [sin, cos] seasonal phase as finite float32 array of shape (2,)."""
    try:
        arr = np.asarray(phase, dtype=np.float32)
    except (TypeError, ValueError) as exc:
        raise ScientificInputError(f"Invalid phase array: {exc}") from exc
    if arr.shape != EXPECTED_PHASE_SHAPE:
        raise ScientificInputError(f"phase shape {arr.shape} != expected {EXPECTED_PHASE_SHAPE}")
    if not np.isfinite(arr).all():
        raise ScientificInputError("phase contains NaN or Inf")
    return arr.copy()


def validate_history(history_physical: object) -> np.ndarray:
    """Validate and copy caller history [3, 6, 32, 36] as finite float32."""
    try:
        arr = np.asarray(history_physical, dtype=np.float32)
    except (TypeError, ValueError) as exc:
        raise ScientificInputError(f"Invalid history_physical array: {exc}") from exc
    if arr.shape != EXPECTED_HISTORY_SHAPE:
        raise ScientificInputError(f"history_physical shape {arr.shape} != expected {EXPECTED_HISTORY_SHAPE}")
    if not np.isfinite(arr).all():
        raise ScientificInputError("history_physical contains NaN or Inf")
    return arr.copy()


def validate_delta(delta_physical: object | None) -> np.ndarray | None:
    """Validate and copy caller perturbation [6, 32, 36] or None."""
    if delta_physical is None:
        return None
    try:
        arr = np.asarray(delta_physical, dtype=np.float32)
    except (TypeError, ValueError) as exc:
        raise ScientificInputError(f"Invalid delta_physical array: {exc}") from exc
    if arr.shape != EXPECTED_DELTA_SHAPE:
        raise ScientificInputError(f"delta_physical shape {arr.shape} != expected {EXPECTED_DELTA_SHAPE}")
    if not np.isfinite(arr).all():
        raise ScientificInputError("delta_physical contains NaN or Inf")
    return arr.copy()


def validate_physical_output(rollout: np.ndarray) -> np.ndarray:
    """Verify rollout finiteness and physical constraints without silent NaN repair."""
    if not np.isfinite(rollout).all():
        raise PhysicalStabilityError("Model rollout produced NaN or Inf values")
    if float(rollout[:, TP_INDEX].min()) < 0.0:
        raise PhysicalStabilityError(f"Negative precipitation produced: {rollout[:, TP_INDEX].min()}")
    t2m = rollout[:, T2M_INDEX]
    t2m_min = float(t2m.min())
    t2m_max = float(t2m.max())
    # Compare using dtype-consistent bounds so float32 representation of 233.15/333.15
    # does not trigger a false positive while preserving strict out-of-range rejection.
    if rollout.dtype == np.float32:
        lo = float(np.float32(T2M_MIN_K))
        hi = float(np.float32(T2M_MAX_K))
    else:
        lo = T2M_MIN_K
        hi = T2M_MAX_K
    if t2m_min < lo or t2m_max > hi:
        raise PhysicalStabilityError(f"Temperature out of bounds [{T2M_MIN_K}, {T2M_MAX_K}]: [{t2m_min}, {t2m_max}]")
    if float(rollout[:, TCWV_INDEX].min()) < 0.0:
        raise PhysicalStabilityError(f"Negative tcwv produced: {rollout[:, TCWV_INDEX].min()}")
    return rollout

