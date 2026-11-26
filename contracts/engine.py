"""Monsoon Twin — Contract and Protocol Definitions (H0 Freeze)

Provides type definitions, schemas, constants, decoding, and hashing
utilities shared across the platform and product adapters.
"""

from __future__ import annotations

import base64
import hashlib
from typing import Any, Protocol, runtime_checkable
import numpy as np

# Grid Coordinates & Channels
NUM_LATS: int = 32
NUM_LONS: int = 36
NUM_CHANNELS: int = 6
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
T2M_MIN_K: float = 180.0
T2M_MAX_K: float = 350.0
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


def canonical_tensor_hash(tensor: np.ndarray) -> str:
    """Compute deterministic SHA-256 hash of a contiguous float32 little-endian array."""
    arr = np.ascontiguousarray(tensor, dtype="<f4")
    hasher = hashlib.sha256()
    hasher.update(str(arr.shape).encode("utf-8"))
    hasher.update(arr.tobytes())
    return hasher.hexdigest()


def canonical_context_hash(
    history_hash: str,
    phase: list[float],
    steps: int,
    model_hash: str,
    grid_hash: str,
) -> str:
    """Compute unique identity hash for a simulation context."""
    hasher = hashlib.sha256()
    hasher.update(f"{history_hash}:{phase[0]:.8f}:{phase[1]:.8f}:{steps}:{model_hash}:{grid_hash}".encode("utf-8"))
    return hasher.hexdigest()


def compute_grid_hash() -> str:
    """Compute stable hash of the coordinate grid definition."""
    hasher = hashlib.sha256()
    lat_bytes = np.array(LATITUDES, dtype="<f8").tobytes()
    lon_bytes = np.array(LONGITUDES, dtype="<f8").tobytes()
    hasher.update(lat_bytes)
    hasher.update(lon_bytes)
    return hasher.hexdigest()


GRID_HASH: str = compute_grid_hash()


def decode_array(data: Any, expected_shape: tuple[int, ...]) -> np.ndarray:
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
    try:
        sin_val, cos_val = float(phase[0]), float(phase[1])
    except (TypeError, ValueError) as e:
        raise ValueError(f"Phase values must be numbers: {e}") from e

    if not (np.isfinite(sin_val) and np.isfinite(cos_val)):
        raise ValueError("Phase values must be finite numbers")
    return [sin_val, cos_val]
