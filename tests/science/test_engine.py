"""Tests for deterministic CPU inference engine, error contracts, and H1 artifacts."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import numpy as np
import pytest

from inference.engine import ClimateEngine, load_engine
from inference.validation import ArtifactLoadError, ScientificInputError

REPO_ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = REPO_ROOT / "artifacts"
DEMO_INPUT = REPO_ROOT / "demo_inputs" / "sample_initial_state.json"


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


@pytest.mark.skipif(not (ARTIFACT_DIR / "manifest.json").is_file(), reason="H1 artifacts not exported yet")
def test_real_engine_contract_determinism_and_horizons() -> None:
    engine = load_engine(ARTIFACT_DIR, device="cpu")
    assert isinstance(engine, ClimateEngine)

    meta = engine.metadata()
    assert meta["channels"] == ["t2m", "tp", "u10", "v10", "msl", "tcwv"]
    assert meta["context_steps"] == 3
    assert meta["max_steps"] == 14

    schema_path = REPO_ROOT / "contracts" / "schemas" / "engine_metadata.json"
    if schema_path.is_file():
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        for req_key in schema["required"]:
            assert req_key in meta, f"Missing contract metadata key: {req_key}"
        assert len(meta["latitudes"]) == 32
        assert len(meta["longitudes"]) == 36
        assert meta["model_hash"] == meta["checkpoint_sha256"]

    hist = _make_sample_history()
    hist_orig = hist.copy()
    phase = np.array([0.42, -0.91], dtype=np.float32)
    zero_delta = np.zeros((6, 32, 36), dtype=np.float32)

    # Horizons 1, 10, 14
    for steps in (1, 10, 14):
        out = engine.rollout(hist, phase, steps, delta_physical=None)
        assert out.dtype == np.float32
        assert out.shape == (steps, 6, 32, 36)
        assert np.isfinite(out).all()
        assert float(out[:, 1].min()) >= 0.0
        assert float(out[:, 5].min()) >= 0.0
        assert 233.15 <= float(out[:, 0].min()) and float(out[:, 0].max()) <= 333.15

    # Caller history must not be mutated
    assert np.array_equal(hist, hist_orig)

    # Zero-shock equality & request-order independence: Prime -> Zero -> Prime
    p1 = engine.rollout(hist, phase, 10, delta_physical=None)
    z1 = engine.rollout(hist, phase, 10, delta_physical=zero_delta)
    p2 = engine.rollout(hist, phase, 10, delta_physical=None)
    assert np.array_equal(p1, z1)
    assert np.array_equal(p1, p2)

    # Non-zero shock alters output
    delta = np.zeros((6, 32, 36), dtype=np.float32)
    delta[0, 5:10, 10:15] = 3.0
    s1 = engine.rollout(hist, phase, 10, delta_physical=delta)
    assert not np.allclose(p1, s1)


@pytest.mark.skipif(not (ARTIFACT_DIR / "manifest.json").is_file(), reason="H1 artifacts not exported yet")
def test_engine_input_validation_errors() -> None:
    engine = load_engine(ARTIFACT_DIR, device="cpu")
    hist = _make_sample_history()
    phase = [0.0, 1.0]

    for bad_steps in (0, 15, True, 1.5, -1):
        with pytest.raises(ScientificInputError):
            engine.rollout(hist, phase, bad_steps)  # type: ignore[arg-type]

    with pytest.raises(ScientificInputError):
        engine.rollout(hist[0], phase, 10)  # wrong shape

    bad_hist = hist.copy()
    bad_hist[0, 0, 0, 0] = np.nan
    with pytest.raises(ScientificInputError):
        engine.rollout(bad_hist, phase, 10)


@pytest.mark.skipif(not DEMO_INPUT.is_file(), reason="Demo input not exported yet")
def test_demo_input_runs_through_real_engine() -> None:
    engine = load_engine(ARTIFACT_DIR, device="cpu")
    demo = json.loads(DEMO_INPUT.read_text(encoding="utf-8"))
    hist = np.asarray(demo["init_states"], dtype=np.float32)
    phase = np.asarray(demo["doy_sincos"], dtype=np.float32)
    out = engine.rollout(hist, phase, int(demo["steps"]), delta_physical=demo["perturbation"])
    assert out.shape == (10, 6, 32, 36)
    assert np.isfinite(out).all()


def test_missing_artifact_raises_load_error(tmp_path: Path) -> None:
    with pytest.raises(ArtifactLoadError):
        load_engine(tmp_path, device="cpu")


def test_engine_import_closure_clean() -> None:
    code = (
        "import sys, inference.engine; "
        "bad = [m for m in ('training', 'data_tools', 'matplotlib', 'xarray', 'netCDF4', 'pandas', 'serve') if m in sys.modules]; "
        "assert not bad, f'Forbidden imports in inference.engine closure: {bad}'"
    )
    proc = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr

