"""Public loader (load_engine) compatibility, dispatch, and tamper tests for C3-A and C6-A."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import shutil
from typing import Any

import numpy as np
import pytest
import torch

import inference.engine as engine_mod
from inference.engine import ClimateEngine, load_engine
from inference.validation import ArtifactLoadError
from models.multiscale import MultiScaleBranchResCNN
from models.transition import MonsoonResCNN

REPO_ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = REPO_ROOT / "artifacts"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _make_sample_history() -> np.ndarray:
    rng = np.random.default_rng(7)
    h = np.zeros((3, 6, 32, 36), dtype=np.float32)
    h[:, 0] = rng.uniform(280.0, 305.0, size=(3, 32, 36))
    h[:, 1] = rng.uniform(0.0, 12.0, size=(3, 32, 36))
    h[:, 2] = rng.normal(0.0, 3.0, size=(3, 32, 36))
    h[:, 3] = rng.normal(0.0, 2.5, size=(3, 32, 36))
    h[:, 4] = rng.uniform(100200.0, 101500.0, size=(3, 32, 36))
    h[:, 5] = rng.uniform(15.0, 55.0, size=(3, 32, 36))
    return h


def _create_synthetic_fixture(
    tmp_path: Path,
    *,
    arch_name: str = "MultiScaleBranchResCNN",
    state_dict: dict[str, torch.Tensor] | None = None,
    arch_overrides: dict[str, Any] | None = None,
) -> Path:
    base_manifest = json.loads((ARTIFACT_DIR / "manifest.json").read_text(encoding="utf-8"))
    shutil.copy2(ARTIFACT_DIR / "static.npz", tmp_path / "static.npz")
    shutil.copy2(ARTIFACT_DIR / "transforms.json", tmp_path / "transforms.json")

    if state_dict is None:
        torch.manual_seed(123)
        if arch_name == "MultiScaleBranchResCNN":
            state_dict = MultiScaleBranchResCNN().state_dict()
        else:
            state_dict = MonsoonResCNN().state_dict()

    ckpt_path = tmp_path / "model.pt"
    torch.save(state_dict, ckpt_path)

    manifest = copy.deepcopy(base_manifest)
    manifest["model_name"] = f"{arch_name}-test"
    if arch_name == "MultiScaleBranchResCNN":
        manifest["architecture"] = {
            "name": "MultiScaleBranchResCNN",
            "version": "1.0.0-test",
            "in_history_days": 3,
            "dynamic_channels": 6,
            "static_channels": 2,
            "phase_dims": 2,
            "hidden_channels": 48,
            "num_blocks": 4,
            "local_dilation": 1,
            "large_dilation": 3,
            "kernel_size": 3,
            "padding_mode": "replicate",
            "predict_residual": True,
        }
    if arch_overrides is not None:
        if isinstance(arch_overrides, dict):
            manifest["architecture"].update(arch_overrides)
        else:
            manifest["architecture"] = arch_overrides

    manifest["checkpoint_path"] = "model.pt"
    manifest["checkpoint_sha256"] = _sha256(ckpt_path)
    manifest["model_hash"] = manifest["checkpoint_sha256"]
    manifest["static_path"] = "static.npz"
    manifest["static_sha256"] = _sha256(tmp_path / "static.npz")
    manifest["transforms_path"] = "transforms.json"
    manifest["transforms_sha256"] = _sha256(tmp_path / "transforms.json")

    (tmp_path / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return tmp_path


@pytest.mark.skipif(not (ARTIFACT_DIR / "manifest.json").is_file(), reason="H1 artifacts missing")
def test_a_existing_c3a_loads_monsoon_rescnn_and_rolls_out() -> None:
    engine = load_engine(ARTIFACT_DIR, device="cpu")
    assert isinstance(engine, ClimateEngine)
    assert type(engine._model) is MonsoonResCNN

    meta = engine.metadata()
    assert meta["architecture"]["name"] == "MonsoonResCNN"
    assert meta["architecture"]["in_history_days"] == 3
    assert meta["architecture"]["dynamic_channels"] == 6
    assert meta["architecture"]["static_channels"] == 2
    assert meta["architecture"]["hidden_channels"] == 48
    assert meta["architecture"]["num_blocks"] == 4

    hist = _make_sample_history()
    phase = np.array([0.42, -0.91], dtype=np.float32)

    out1_a = engine.rollout(hist, phase, steps=1)
    out1_b = engine.rollout(hist, phase, steps=1)
    assert out1_a.shape == (1, 6, 32, 36)
    assert np.isfinite(out1_a).all()
    assert np.array_equal(out1_a, out1_b)

    out10_a = engine.rollout(hist, phase, steps=10)
    out10_b = engine.rollout(hist, phase, steps=10)
    assert out10_a.shape == (10, 6, 32, 36)
    assert np.isfinite(out10_a).all()
    assert np.array_equal(out10_a, out10_b)


@pytest.mark.skipif(not (ARTIFACT_DIR / "manifest.json").is_file(), reason="H1 artifacts missing")
def test_b_synthetic_c6a_loads_through_public_load_engine(tmp_path: Path) -> None:
    art_dir = _create_synthetic_fixture(tmp_path, arch_name="MultiScaleBranchResCNN")
    engine = load_engine(art_dir, device="cpu")
    assert isinstance(engine, ClimateEngine)
    assert type(engine._model) is MultiScaleBranchResCNN

    meta = engine.metadata()
    assert meta["architecture"]["name"] == "MultiScaleBranchResCNN"
    assert meta["architecture"]["local_dilation"] == 1
    assert meta["architecture"]["large_dilation"] == 3

    hist = _make_sample_history()
    phase = np.array([0.42, -0.91], dtype=np.float32)

    out1_a = engine.rollout(hist, phase, steps=1)
    out1_b = engine.rollout(hist, phase, steps=1)
    assert out1_a.shape == (1, 6, 32, 36)
    assert np.isfinite(out1_a).all()
    assert np.array_equal(out1_a, out1_b)

    out10_a = engine.rollout(hist, phase, steps=10)
    out10_b = engine.rollout(hist, phase, steps=10)
    assert out10_a.shape == (10, 6, 32, 36)
    assert np.isfinite(out10_a).all()
    assert np.array_equal(out10_a, out10_b)


@pytest.mark.skipif(not (ARTIFACT_DIR / "manifest.json").is_file(), reason="H1 artifacts missing")
@pytest.mark.parametrize(
    "case_name,override",
    [
        ("unknown_name", {"name": "UnknownResCNN"}),
        ("missing_name", {"name": None}),
        ("empty_name", {"name": ""}),
        ("whitespace_name", {"name": "   "}),
        ("name_wrong_type", {"name": 123}),
        ("arch_wrong_type", "MultiScaleBranchResCNN"),
        ("invalid_channel_dim", {"dynamic_channels": 5}),
        ("invalid_history_dim", {"in_history_days": 2}),
        ("invalid_hidden_odd", {"hidden_channels": 47}),
        ("invalid_hidden_zero", {"hidden_channels": 0}),
        ("invalid_hidden_unapproved", {"hidden_channels": 32}),
    ],
)
def test_c_invalid_architecture_rejected_before_torch_load(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    case_name: str,
    override: Any,
) -> None:
    art_dir = _create_synthetic_fixture(
        tmp_path,
        arch_name="MultiScaleBranchResCNN",
        arch_overrides=override,
    )
    if case_name == "missing_name":
        manifest = json.loads((art_dir / "manifest.json").read_text(encoding="utf-8"))
        manifest["architecture"].pop("name", None)
        (art_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def _forbid_torch_load(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("torch.load must not be called for invalid architecture metadata")

    monkeypatch.setattr(engine_mod.torch, "load", _forbid_torch_load)
    with pytest.raises(ArtifactLoadError):
        load_engine(art_dir, device="cpu")


@pytest.mark.skipif(not (ARTIFACT_DIR / "manifest.json").is_file(), reason="H1 artifacts missing")
def test_c_missing_c6a_dilation_field_rejected(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    art_dir = _create_synthetic_fixture(tmp_path, arch_name="MultiScaleBranchResCNN")
    manifest = json.loads((art_dir / "manifest.json").read_text(encoding="utf-8"))
    manifest["architecture"].pop("large_dilation")
    (art_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def _forbid_torch_load(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("torch.load must not be called when large_dilation is missing")

    monkeypatch.setattr(engine_mod.torch, "load", _forbid_torch_load)
    with pytest.raises(ArtifactLoadError, match="large_dilation"):
        load_engine(art_dir, device="cpu")


@pytest.mark.skipif(not (ARTIFACT_DIR / "manifest.json").is_file(), reason="H1 artifacts missing")
def test_d_cross_architecture_state_dict_incompatibility(tmp_path: Path) -> None:
    c3_dir = tmp_path / "c3_with_c6_weights"
    c3_dir.mkdir()
    _create_synthetic_fixture(
        c3_dir,
        arch_name="MonsoonResCNN",
        state_dict=MultiScaleBranchResCNN().state_dict(),
    )
    with pytest.raises(ArtifactLoadError):
        load_engine(c3_dir, device="cpu")

    c6_dir = tmp_path / "c6_with_c3_weights"
    c6_dir.mkdir()
    _create_synthetic_fixture(
        c6_dir,
        arch_name="MultiScaleBranchResCNN",
        state_dict=MonsoonResCNN().state_dict(),
    )
    with pytest.raises(ArtifactLoadError):
        load_engine(c6_dir, device="cpu")


@pytest.mark.skipif(not (ARTIFACT_DIR / "manifest.json").is_file(), reason="H1 artifacts missing")
@pytest.mark.parametrize("arch_name", ["MonsoonResCNN", "MultiScaleBranchResCNN"])
@pytest.mark.parametrize(
    "target_file,expected_label",
    [
        ("model.pt", "checkpoint"),
        ("static.npz", "static"),
        ("transforms.json", "transforms"),
    ],
)
def test_e_hash_tampering_rejected_for_both_architectures(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    arch_name: str,
    target_file: str,
    expected_label: str,
) -> None:
    art_dir = _create_synthetic_fixture(tmp_path, arch_name=arch_name)
    tamper_path = art_dir / target_file
    raw = bytearray(tamper_path.read_bytes())
    raw[-1] ^= 0x01
    tamper_path.write_bytes(bytes(raw))

    def _forbid_torch_load(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("torch.load must not be called on tampered artifacts")

    monkeypatch.setattr(engine_mod.torch, "load", _forbid_torch_load)
    with pytest.raises(ArtifactLoadError, match=f"SHA256 mismatch for {expected_label}"):
        load_engine(art_dir, device="cpu")

