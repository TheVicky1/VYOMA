"""Monsoon Twin — Contract and Protocol Definitions (H0 Freeze)

Provides type definitions, schemas, constants, decoding, and hashing
utilities shared across the platform and product adapters.
"""

from __future__ import annotations

import base64
import hashlib
import json
import numbers
from typing import Any, Protocol, runtime_checkable
import numpy as np

# Grid Coordinates & Channels
NUM_LATS: int = 32
NUM_LONS: int = 36
NUM_CHANNELS: int = 6
GRID_SHAPE: tuple[int, int] = (NUM_LATS, NUM_LONS)
CONTEXT_STEPS: int = 3
MAX_STEPS: int = 14
MIN_STEPS: int = 1

# Latitudes: rows 0..31 -> 6.5..37.5 N (South to North)
LATITUDES: list[float] = [6.5 + float(i) for i in range(NUM_LATS)]
# Longitudes: cols 0..35 -> 65.5..100.5 E (West to East)
LONGITUDES: list[float] = [65.5 + float(j) for j in range(NUM_LONS)]

CHANNELS: list[str] = ["t2m", "tp", "u10", "v10", "msl", "tcwv"]
UNITS: list[str] = ["K", "mm/day", "m/s", "m/s", "Pa", "kg/m^2"]

# Bounds for sanity checks
T2M_MIN_K: float = 233.15
T2M_MAX_K: float = 333.15
TP_MIN_MM: float = 0.0


@runtime_checkable
class ClimateEngine(Protocol):
    """Protocol for the scientific forecast engine loaded from checkpoints."""

    def metadata(self) -> dict[str, Any]:
        """Return engine metadata dictionary."""
        ...

    def rollout(
        self,
        history_physical: np.ndarray,
        phase: list[float],
        steps: int,
        delta_physical: np.ndarray | None = None,
    ) -> np.ndarray:
        """Run recursive physical rollout.

        Args:
            history_physical: float32 array [3, 6, 32, 36], oldest first
            phase: [sin, cos] floats for last observed day
            steps: integer 1..14
            delta_physical: optional float32 array [6, 32, 36] applied to last day

        Returns:
            np.ndarray: shape [steps, 6, 32, 36], float32 in physical units
        """
        ...


# Protocol alias for tests and verification consumers
ClimateEngineProtocol = ClimateEngine


def canonical_tensor_hash(tensor: np.ndarray) -> str:
    """Compute deterministic SHA-256 hash of a contiguous float32 little-endian array."""
    arr = np.ascontiguousarray(tensor, dtype="<f4")
    hasher = hashlib.sha256()
    hasher.update(str(arr.shape).encode("utf-8"))
    hasher.update(arr.tobytes())
    return hasher.hexdigest()


def canonical_context_hash(
    history_hash: str, phase: list[float], steps: int,
    model_hash: str, grid_hash: str, transform_version: str = "v1",
    schema_version: str = "1.1.0",
) -> str:
    """Versioned context identity; includes transforms and exact finite phase values.

    Defaults preserve existing callers until H1 migrates metadata wiring.
    Production callers must pass the actual transform_version explicitly.
    """
    payload = {
        "schema_version": schema_version, "history_hash": history_hash,
        "phase": validate_phase(phase), "steps": validate_steps(steps),
        "model_hash": model_hash, "grid_hash": grid_hash,
        "transform_version": transform_version,
    }
    for key in ("schema_version", "history_hash", "model_hash", "grid_hash", "transform_version"):
        if not isinstance(payload[key], str) or not payload[key].strip():
            raise ValueError(f"{key} must be a nonempty string")
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def compute_grid_hash() -> str:
    """Compute stable hash of the coordinate grid definition."""
    hasher = hashlib.sha256()
    lat_bytes = np.array(LATITUDES, dtype="<f8").tobytes()
    lon_bytes = np.array(LONGITUDES, dtype="<f8").tobytes()
    hasher.update(lat_bytes)
    hasher.update(lon_bytes)
    return hasher.hexdigest()


GRID_HASH: str = compute_grid_hash()


def decode_array(data: Any, expected_shape: tuple[int, ...], name: str = "array") -> np.ndarray:
    """Decode and validate a tensor from either a nested list or a dict with b64 and shape.

    Args:
        data: Nested list or dict with keys {'b64': str, 'shape': list[int]}
        expected_shape: Expected tuple of dimensions, e.g. (3, 6, 32, 36)

    Returns:
        np.ndarray of type float32, contiguous, matching expected_shape

    Raises:
        ValueError: If shape mismatch, malformed base64, size exceeded, or non-finite values.
    """
    if data is None:
        raise ValueError("Array data cannot be None")

    if isinstance(data, dict):
        if "b64" not in data or "shape" not in data:
            raise ValueError("Encoded array dict must contain 'b64' and 'shape' keys")
        if not isinstance(data["shape"], list) or any(type(v) is not int for v in data["shape"]):
            raise ValueError("Encoded shape must be a list of integer dimensions")
        shape = tuple(data["shape"])
        if shape != expected_shape:
            raise ValueError(f"Decoded shape {shape} does not match expected shape {expected_shape}")

        expected_bytes = int(np.prod(expected_shape)) * 4
        # Guard against unbounded base64 strings (max 80MB payload protection)
        b64_str = data["b64"]
        if not isinstance(b64_str, str):
            raise ValueError("'b64' field must be a base64 encoded string")
        if len(b64_str) > expected_bytes * 2 + 1024:
            raise ValueError("Encoded string exceeds maximum allowed byte size")

        try:
            raw_bytes = base64.b64decode(b64_str, validate=True)
        except Exception as e:
            raise ValueError(f"Invalid base64 payload: {e}") from e

        if len(raw_bytes) != expected_bytes:
            raise ValueError(
                f"Decoded byte length {len(raw_bytes)} does not match expected {expected_bytes} for {expected_shape}"
            )

        arr = np.frombuffer(raw_bytes, dtype="<f4").reshape(expected_shape).copy()
    elif isinstance(data, (list, tuple)):
        def check_list(node, dims):
            if dims:
                if not isinstance(node, (list, tuple)) or len(node) != dims[0]:
                    raise ValueError("Nested array dimensions do not match expected shape")
                for child in node:
                    check_list(child, dims[1:])
            elif isinstance(node, (bool, np.bool_)) or not isinstance(node, numbers.Real):
                raise ValueError("Array elements must be real numbers, not booleans or strings")
        check_list(data, expected_shape)
        try:
            arr = np.asarray(data, dtype=np.float32)
        except (ValueError, TypeError) as e:
            raise ValueError(f"Malformed nested list array: {e}") from e

        if arr.shape != expected_shape:
            raise ValueError(f"Array shape {arr.shape} does not match expected shape {expected_shape}")
    else:
        raise ValueError(f"Unsupported array format: expected list or dict with b64, got {type(data).__name__}")

    if not np.all(np.isfinite(arr)):
        raise ValueError("Array contains non-finite values (NaN or Inf)")
    if np.any(np.abs(arr) > 1e7):
        raise ValueError("Array contains values exceeding physical or numerical stability bounds (>1e7)")

    return np.ascontiguousarray(arr, dtype=np.float32)


def validate_steps(steps: Any) -> int:
    """Validate steps is an integer strictly in 1..14 (no booleans, no floats)."""
    if isinstance(steps, bool):
        raise ValueError("Steps cannot be a boolean")
    if not isinstance(steps, (int, np.integer)):
        raise ValueError(f"Steps must be an integer, got {type(steps).__name__}")
    s = int(steps)
    if s < MIN_STEPS or s > MAX_STEPS:
        raise ValueError(f"Steps must be between {MIN_STEPS} and {MAX_STEPS}, got {s}")
    return s


def validate_phase(phase: Any) -> list[float]:
    """Validate phase is a 2-element list of finite floats [sin, cos]."""
    if not isinstance(phase, (list, tuple)) or len(phase) != 2:
        raise ValueError(f"Phase must be a 2-element list [sin, cos], got {phase}")
    if any(isinstance(v, (bool, np.bool_)) or not isinstance(v, numbers.Real) for v in phase):
        raise ValueError("Phase values must be real numbers, not booleans or strings")
    try:
        sin_val, cos_val = float(phase[0]), float(phase[1])
    except (TypeError, ValueError) as e:
        raise ValueError(f"Phase values must be numbers: {e}") from e

    if not (np.isfinite(sin_val) and np.isfinite(cos_val)):
        raise ValueError("Phase values must be finite numbers")
    norm_sq = sin_val * sin_val + cos_val * cos_val
    if abs(norm_sq - 1.0) > 0.1:
        raise ValueError(f"Phase vector must lie on unit circle (sin^2 + cos^2 = 1), got norm^2 = {norm_sq:.4f}")
    return [sin_val, cos_val]


def validate_rollout(
    rollout: np.ndarray,
    steps: int | None = None,
    expected_steps: int | None = None,
) -> np.ndarray:
    """Validate, never repair, engine output. HTTP wiring is an H1 task."""
    actual_steps = steps if steps is not None else expected_steps
    if actual_steps is None:
        raise ValueError("Either 'steps' or 'expected_steps' must be provided")
    expected = (validate_steps(actual_steps), NUM_CHANNELS, NUM_LATS, NUM_LONS)
    if not isinstance(rollout, np.ndarray) or rollout.shape != expected:
        raise ValueError(f"Engine output must be an ndarray with shape {expected}")
    if rollout.dtype.kind != "f" or not np.isfinite(rollout).all():
        raise ValueError("Engine output must contain finite floating point values")
    if np.any(rollout[:, 1] < TP_MIN_MM):
        raise ValueError("Engine output contains negative precipitation")
    if np.any(rollout[:, 0] < T2M_MIN_K) or np.any(rollout[:, 0] > T2M_MAX_K):
        raise ValueError("Engine output temperature outside [233.15, 333.15] K")
    if np.any(rollout[:, 5] < 0):
        raise ValueError("Engine output contains negative column water")
    return rollout
