"""Tests for C6-A Gate 2 training architecture dispatch, config, and artifact isolation."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest
import torch
import yaml

from inference.engine import load_engine
from inference.transforms import fit_transform_params
from models.multiscale import MultiScaleBranchResCNN
from models.transition import MonsoonResCNN
import training.train as train_mod
from training.train import (
    build_training_model,
    load_training_checkpoint,
    save_training_checkpoint,
    train_and_export,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_yaml(rel_path: str) -> dict[str, Any]:
    return yaml.safe_load((REPO_ROOT / rel_path).read_text(encoding="utf-8"))


def test_1_c3a_config_constructs_monsoon_rescnn() -> None:
    c3a_cfg = _load_yaml("configs/ml/c3a.yaml")
    model_cfg = _load_yaml(c3a_cfg["model_config"])
    model = build_training_model(model_cfg)
    assert type(model) is MonsoonResCNN
    assert sum(p.numel() for p in model.parameters()) == 179_286


def test_2_c5a_config_constructs_monsoon_rescnn() -> None:
    c5a_cfg = _load_yaml("configs/ml/c5a_retry.yaml")
    model_cfg = _load_yaml(c5a_cfg["model_config"])
    model = build_training_model(model_cfg)
    assert type(model) is MonsoonResCNN
    assert sum(p.numel() for p in model.parameters()) == 179_286


def test_3_and_4_c6a_config_constructs_multiscale_with_exact_params() -> None:
    c6a_cfg = _load_yaml("configs/ml/c6a.yaml")
    model_cfg = _load_yaml(c6a_cfg["model_config"])
    model = build_training_model(model_cfg)
    assert type(model) is MultiScaleBranchResCNN
    assert sum(p.numel() for p in model.parameters()) == 179_286


def test_5_all_seven_c6a_fields_explicit_and_validated() -> None:
    model_cfg = _load_yaml("configs/ml/model_c6a.yaml")
    arch = model_cfg["architecture"]
    required_seven = (
        "in_history_days",
        "dynamic_channels",
        "static_channels",
        "hidden_channels",
        "num_blocks",
        "local_dilation",
        "large_dilation",
    )
    for field in required_seven:
        assert field in arch
        bad_cfg = copy.deepcopy(model_cfg)
        bad_cfg["architecture"].pop(field)
        with pytest.raises(ValueError, match=field):
            build_training_model(bad_cfg)


def test_6_malformed_architecture_fails_before_training_loop(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    data_cfg = _load_yaml("configs/ml/data.yaml")
    c6a_cfg = _load_yaml("configs/ml/c6a.yaml")
    bad_model_cfg = _load_yaml("configs/ml/model_c6a.yaml")
    bad_model_cfg["architecture"]["large_dilation"] = 2  # unapproved

    def _forbid_open(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("Dataset must not be opened when architecture config is invalid")

    monkeypatch.setattr(train_mod.xr, "open_dataset", _forbid_open)
    with pytest.raises(ValueError, match="large_dilation"):
        train_and_export(
            repo_root=REPO_ROOT,
            data_cfg=data_cfg,
            model_cfg=bad_model_cfg,
            train_cfg=c6a_cfg,
            checkpoint_out_dir=tmp_path / "ckpt",
            artifacts_out_dir=tmp_path / "art",
            export_demo=False,
        )


@pytest.mark.parametrize("bad_name", ["UnknownNet", "", "   ", None, 123])
def test_7_unknown_or_invalid_architecture_names_fail_explicitly(bad_name: Any) -> None:
    bad_cfg = _load_yaml("configs/ml/model_c6a.yaml")
    bad_cfg["architecture"]["name"] = bad_name
    with pytest.raises(ValueError):
        build_training_model(bad_cfg)


def test_8_and_9_no_cross_architecture_confusion() -> None:
    # C6-A config cannot instantiate MonsoonResCNN
    c6a_model_cfg = _load_yaml("configs/ml/model_c6a.yaml")
    c6a_model = build_training_model(c6a_model_cfg)
    assert type(c6a_model) is MultiScaleBranchResCNN
    assert type(c6a_model) is not MonsoonResCNN

    # MonsoonResCNN config cannot include C6-A dilation fields
    bad_c3 = _load_yaml("configs/ml/model.yaml")
    bad_c3["architecture"]["large_dilation"] = 3
    with pytest.raises(ValueError, match="large_dilation"):
        build_training_model(bad_c3)


def test_10_checkpoint_metadata_and_manifest_consistency_roundtrip(tmp_path: Path) -> None:
    c6a_model_cfg = _load_yaml("configs/ml/model_c6a.yaml")
    arch = c6a_model_cfg["architecture"]
    model = build_training_model(c6a_model_cfg)
    opt = torch.optim.AdamW(model.parameters(), lr=1e-3)

    resume_path = tmp_path / "resume_stage1_h1.pt"
    save_training_checkpoint(
        resume_path,
        model=model,
        optimizer=opt,
        scheduler=None,
        stage_idx=0,
        epoch=1,
        global_step=1,
        best_val_loss=0.1,
        metadata={
            "architecture_name": type(model).__name__,
            "architecture": dict(arch),
            "parameter_count": sum(p.numel() for p in model.parameters()),
        },
    )

    # Loading C6-A resume checkpoint into MonsoonResCNN must fail
    baseline_model = MonsoonResCNN()
    with pytest.raises(ValueError, match="Checkpoint architecture mismatch"):
        load_training_checkpoint(resume_path, baseline_model, restore_rng=False)

    # Loading into MultiScaleBranchResCNN succeeds
    reloaded = build_training_model(c6a_model_cfg)
    ckpt = load_training_checkpoint(resume_path, reloaded, restore_rng=False)
    assert ckpt["metadata"]["architecture_name"] == "MultiScaleBranchResCNN"
    assert ckpt["metadata"]["parameter_count"] == 179_286

    # Synthetic manifest generated with C6-A architecture loads via public load_engine
    art_dir = tmp_path / "art"
    art_dir.mkdir()
    ckpt_file = art_dir / "model.pt"
    torch.save(model.state_dict(), ckpt_file)
    static_phys = np.ones((2, 32, 36), dtype=np.float32)
    static_file = art_dir / "static.npz"
    np.savez_compressed(static_file, static=static_phys)
    dummy_data = np.ones((4, 6, 32, 36), dtype=np.float32)
    dummy_data[:, 0] = 290.0
    dummy_data[:, 4] = 101000.0
    params = fit_transform_params(dummy_data, static_phys)
    tf_file = art_dir / "transforms.json"
    params.save(tf_file)

    manifest = {
        "schema_version": "1.0.0",
        "model_name": f"{arch['name']}-{arch['version']}",
        "model_hash": hashlib.sha256(ckpt_file.read_bytes()).hexdigest(),
        "architecture": arch,
        "checkpoint_path": "model.pt",
        "checkpoint_sha256": hashlib.sha256(ckpt_file.read_bytes()).hexdigest(),
        "static_path": "static.npz",
        "static_sha256": hashlib.sha256(static_file.read_bytes()).hexdigest(),
        "transforms_path": "transforms.json",
        "transforms_sha256": hashlib.sha256(tf_file.read_bytes()).hexdigest(),
        "transform_version": params.version,
        "channels": ["t2m", "tp", "u10", "v10", "msl", "tcwv"],
    }
    (art_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    engine = load_engine(art_dir, device="cpu")
    assert type(engine._model) is MultiScaleBranchResCNN


def test_11_c6a_output_paths_isolated_and_protected(monkeypatch: pytest.MonkeyPatch) -> None:
    c6a_cfg = _load_yaml("configs/ml/c6a.yaml")
    c6a_model_cfg = _load_yaml(c6a_cfg["model_config"])
    data_cfg = _load_yaml(c6a_cfg["data_config"])

    assert c6a_cfg["output"]["checkpoint_dir"] == "checkpoints/candidates/c6/c6a"
    assert c6a_cfg["output"]["artifacts_dir"] == "artifacts/candidates/c6/c6a"

    def _forbid_open(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("Dataset must not be opened when output paths are unsafe")

    monkeypatch.setattr(train_mod.xr, "open_dataset", _forbid_open)

    # Default (None) output dirs must be refused for C6-A
    with pytest.raises(ValueError, match="requires explicit"):
        train_and_export(
            repo_root=REPO_ROOT,
            data_cfg=data_cfg,
            model_cfg=c6a_model_cfg,
            train_cfg=c6a_cfg,
            checkpoint_out_dir=None,
            artifacts_out_dir=None,
            export_demo=False,
        )

    # Colliding with C3-A or C5-A protected directories must be refused
    for protected_ckpt, protected_art in (
        (REPO_ROOT / "checkpoints", REPO_ROOT / "artifacts"),
        (REPO_ROOT / "checkpoints/candidates/c3/c3a", REPO_ROOT / "artifacts/candidates/c3/c3a"),
        (REPO_ROOT / "checkpoints/candidates/c5/c5a_retry", REPO_ROOT / "artifacts/candidates/c5/c5a_retry"),
    ):
        with pytest.raises(ValueError, match="collides with protected"):
            train_and_export(
                repo_root=REPO_ROOT,
                data_cfg=data_cfg,
                model_cfg=c6a_model_cfg,
                train_cfg=c6a_cfg,
                checkpoint_out_dir=protected_ckpt,
                artifacts_out_dir=protected_art,
                export_demo=False,
            )


def test_12_c6a_optimization_protocol_matches_c3a() -> None:
    c3a = _load_yaml("configs/ml/c3a.yaml")
    c6a = _load_yaml("configs/ml/c6a.yaml")
    for key in (
        "seed",
        "deterministic",
        "data_config",
        "optimizer",
        "scheduler",
        "batch_size",
        "grad_clip_norm",
        "stage1_epochs",
        "rollout_curriculum",
        "loss_weights",
    ):
        assert c6a[key] == c3a[key], f"Mismatch on protocol key {key!r}"

