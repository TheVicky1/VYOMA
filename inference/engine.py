"""Public scientific inference engine entrypoint: load_engine & ClimateEngine."""

from __future__ import annotations

from collections.abc import Mapping
import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import torch

from inference.rollout import run_autoregressive_rollout
from inference.transforms import TransformParams
from inference.validation import (
    ArtifactLoadError,
    validate_delta,
    validate_history,
    validate_phase,
    validate_steps,
)
from models.multiscale import MultiScaleBranchResCNN
from models.transition import MonsoonResCNN


_APPROVED_C6A_CONFIG: dict[str, int] = {
    "in_history_days": 3,
    "dynamic_channels": 6,
    "static_channels": 2,
    "hidden_channels": 48,
    "num_blocks": 4,
    "local_dilation": 1,
    "large_dilation": 3,
}


def _require_int_field(arch: Mapping[str, Any], key: str, *, min_value: int = 1) -> int:
    if key not in arch:
        raise ArtifactLoadError(f"Manifest architecture missing required field: {key}")
    val = arch[key]
    if isinstance(val, bool) or not isinstance(val, int):
        raise ArtifactLoadError(
            f"Manifest architecture field {key!r} must be an integer, got {type(val).__name__}"
        )
    if val < min_value:
        raise ArtifactLoadError(
            f"Manifest architecture field {key!r} must be >= {min_value}, got {val}"
        )
    return val


def _build_model_from_manifest(architecture: Any) -> torch.nn.Module:
    """Instantiate the model specified by manifest['architecture'] without fallback."""
    if not isinstance(architecture, Mapping):
        raise ArtifactLoadError(
            f"Manifest 'architecture' must be a mapping, got {type(architecture).__name__}"
        )

    name = architecture.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ArtifactLoadError(
            f"Manifest 'architecture.name' must be a non-empty string, got {name!r}"
        )

    if name == "MonsoonResCNN":
        history_days = _require_int_field(architecture, "in_history_days")
        dynamic_channels = _require_int_field(architecture, "dynamic_channels")
        static_channels = _require_int_field(architecture, "static_channels")
        hidden_channels = _require_int_field(architecture, "hidden_channels")
        num_blocks = _require_int_field(architecture, "num_blocks")
        return MonsoonResCNN(
            history_days=history_days,
            dynamic_channels=dynamic_channels,
            static_channels=static_channels,
            hidden_channels=hidden_channels,
            num_blocks=num_blocks,
        )

    if name == "MultiScaleBranchResCNN":
        parsed = {k: _require_int_field(architecture, k) for k in _APPROVED_C6A_CONFIG}
        if parsed["hidden_channels"] % 2 != 0:
            raise ArtifactLoadError(
                "MultiScaleBranchResCNN requires even hidden_channels, "
                f"got {parsed['hidden_channels']}"
            )
        for key, expected in _APPROVED_C6A_CONFIG.items():
            if parsed[key] != expected:
                raise ArtifactLoadError(
                    f"Unsupported MultiScaleBranchResCNN {key}={parsed[key]}; "
                    f"approved C6-A configuration requires {expected}"
                )
        return MultiScaleBranchResCNN(
            history_days=parsed["in_history_days"],
            dynamic_channels=parsed["dynamic_channels"],
            static_channels=parsed["static_channels"],
            hidden_channels=parsed["hidden_channels"],
            num_blocks=parsed["num_blocks"],
            local_dilation=parsed["local_dilation"],
            large_dilation=parsed["large_dilation"],
        )

    raise ArtifactLoadError(f"Unsupported architecture name: {name!r}")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


class ClimateEngine:
    """Deterministic CPU climate simulation engine."""

    def __init__(
        self,
        model: torch.nn.Module,
        static_physical: np.ndarray,
        transform_params: TransformParams,
        manifest: dict[str, Any],
        device: str = "cpu",
    ) -> None:
        self._model = model
        self._static_physical = static_physical.astype(np.float32, copy=True)
        self._transform_params = transform_params
        self._manifest = copy.deepcopy(manifest)
        self._device = device

    def metadata(self) -> dict[str, Any]:
        """Return a defensive copy of the scientific artifact manifest."""
        return copy.deepcopy(self._manifest)

    def rollout(
        self,
        history_physical: np.ndarray,
        phase: list[float] | tuple[float, float] | np.ndarray,
        steps: int,
        delta_physical: np.ndarray | None = None,
    ) -> np.ndarray:
        """Simulate `steps` daily weather states from 3-day physical history.

        Args:
            history_physical: float32 [3, 6, 32, 36] oldest first, physical units.
            phase: [sin, cos] for the last observed input day.
            steps: integer forecast horizon in [1, 14].
            delta_physical: optional float32 [6, 32, 36] physical perturbation added
                once to the last observed input day (`history[-1]`).

        Returns:
            float32 numpy.ndarray of shape [steps, 6, 32, 36] in physical units.
        """
        hist = validate_history(history_physical)
        phase_arr = validate_phase(phase)
        n_steps = validate_steps(steps)
        delta = validate_delta(delta_physical)

        if delta is not None:
            hist[-1] = hist[-1] + delta

        return run_autoregressive_rollout(
            model=self._model,
            history_physical=hist,
            static_physical=self._static_physical,
            phase_init=phase_arr,
            steps=n_steps,
            params=self._transform_params,
            device=self._device,
        )


def load_engine(artifact_dir: str | Path, device: str = "cpu") -> ClimateEngine:
    """Load and verify model checkpoint, static fields, transforms, and manifest once."""
    if device != "cpu":
        raise ArtifactLoadError(f"Official engine supports device='cpu' only, got {device!r}")

    art_dir = Path(artifact_dir)
    manifest_path = art_dir / "manifest.json"
    if not manifest_path.is_file():
        raise ArtifactLoadError(f"Missing artifact manifest: {manifest_path}")

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ArtifactLoadError(f"Corrupt manifest.json: {exc}") from exc

    required_keys = (
        "schema_version",
        "model_name",
        "architecture",
        "checkpoint_path",
        "checkpoint_sha256",
        "static_path",
        "static_sha256",
        "transforms_path",
        "transforms_sha256",
        "transform_version",
        "channels",
    )
    for k in required_keys:
        if k not in manifest:
            raise ArtifactLoadError(f"Manifest missing required key: {k}")

    if tuple(manifest["channels"]) != ("t2m", "tp", "u10", "v10", "msl", "tcwv"):
        raise ArtifactLoadError(f"Incompatible channel order in manifest: {manifest['channels']}")

    ckpt_path = (art_dir / manifest["checkpoint_path"]).resolve()
    static_path = (art_dir / manifest["static_path"]).resolve()
    transforms_path = (art_dir / manifest["transforms_path"]).resolve()

    for label, p, expected_hash in (
        ("checkpoint", ckpt_path, manifest["checkpoint_sha256"]),
        ("static", static_path, manifest["static_sha256"]),
        ("transforms", transforms_path, manifest["transforms_sha256"]),
    ):
        if not p.is_file():
            raise ArtifactLoadError(f"Missing {label} artifact: {p}")
        actual_hash = _sha256_file(p)
        if actual_hash != expected_hash:
            if p.suffix == ".json":
                raw_bytes = p.read_bytes()
                if b"\r\n" in raw_bytes:
                    raw_normalized = raw_bytes.replace(b"\r\n", b"\n")
                    if hashlib.sha256(raw_normalized).hexdigest() == expected_hash:
                        try:
                            p.write_bytes(raw_normalized)
                        except OSError:
                            pass
                        actual_hash = expected_hash
            if actual_hash != expected_hash:
                raise ArtifactLoadError(
                    f"SHA256 mismatch for {label} ({p}): expected {expected_hash}, got {actual_hash}"
                )

    try:
        transforms = TransformParams.load(transforms_path)
    except Exception as exc:
        raise ArtifactLoadError(f"Failed to load transforms: {exc}") from exc

    if transforms.version != manifest["transform_version"]:
        raise ArtifactLoadError(
            f"Transform version mismatch: manifest={manifest['transform_version']} vs file={transforms.version}"
        )

    try:
        with np.load(static_path) as st_npz:
            static_phys = np.asarray(st_npz["static"], dtype=np.float32)
    except Exception as exc:
        raise ArtifactLoadError(f"Failed to load static fields: {exc}") from exc

    if static_phys.shape != (2, 32, 36) or not np.isfinite(static_phys).all():
        raise ArtifactLoadError(f"Invalid static fields shape/finiteness: {static_phys.shape}")

    model = _build_model_from_manifest(manifest["architecture"])

    try:
        state_dict = torch.load(ckpt_path, map_location="cpu", weights_only=True)
        model.load_state_dict(state_dict, strict=True)
    except Exception as exc:
        raise ArtifactLoadError(f"Failed to load model checkpoint: {exc}") from exc

    model.to(device)
    model.eval()

    return ClimateEngine(
        model=model,
        static_physical=static_phys,
        transform_params=transforms,
        manifest=manifest,
        device=device,
    )

