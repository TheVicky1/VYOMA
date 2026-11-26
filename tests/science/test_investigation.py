"""Independent mathematical & adversarial verification tests for V3.5 investigation."""

from __future__ import annotations

import json
import math
from pathlib import Path
import shutil

import numpy as np
import pytest

from inference.engine import load_engine
from inference.transforms import (
    T2M_MAX_K,
    T2M_MIN_K,
    TP_INDEX,
    TransformParams,
    advance_phase,
    denormalize_dynamic_np,
    normalize_dynamic_np,
)
from inference.validation import ArtifactLoadError, PhysicalStabilityError, ScientificInputError, validate_physical_output

REPO_ROOT = Path(__file__).resolve().parents[2]
ARTIFACT_DIR = REPO_ROOT / "artifacts"


def _hand_params() -> TransformParams:
    return TransformParams(
        version="hand_test",
        channels=("t2m", "tp", "u10", "v10", "msl", "tcwv"),
        dynamic_mean=(290.0, 1.0, 0.5, -0.5, 101000.0, 30.0),
        dynamic_std=(10.0, 2.0, 3.0, 2.0, 500.0, 15.0),
        static_channels=("land_sea_mask", "orography_m"),
        static_mean=(0.5, 1000.0),
        static_std=(0.5, 1000.0),
        tp_log1p=True,
    )


def test_hand_computed_transforms_all_regimes() -> None:
    """Independently verify hand-computed z-score + log1p(tp) forward and inverse math."""
    p = _hand_params()
    x = np.zeros((1, 6, 32, 36), dtype=np.float32)
    x[:, 0] = 300.0        # (300 - 290) / 10 = +1.0
    x[:, 1] = 0.0          # (log1p(0) - 1.0) / 2.0 = -0.5
    x[:, 2] = 3.5          # (3.5 - 0.5) / 3.0 = +1.0
    x[:, 3] = -2.5         # (-2.5 - (-0.5)) / 2.0 = -1.0
    x[:, 4] = 101500.0     # (101500 - 101000) / 500 = +1.0
    x[:, 5] = 45.0         # (45 - 30) / 15 = +1.0

    z = normalize_dynamic_np(x, p)
    assert np.allclose(z[:, 0], 1.0, atol=1e-6)
    assert np.allclose(z[:, 1], -0.5, atol=1e-6)
    assert np.allclose(z[:, 2], 1.0, atol=1e-6)
    assert np.allclose(z[:, 3], -1.0, atol=1e-6)
    assert np.allclose(z[:, 4], 1.0, atol=1e-6)
    assert np.allclose(z[:, 5], 1.0, atol=1e-6)

    rec = denormalize_dynamic_np(z, p)
    assert np.allclose(rec, x, rtol=1e-5, atol=1e-4)

    # Tiny and heavy rainfall round trips
    for rain_val in (1e-5, 0.01, 10.0, 250.0):
        x_rain = x.copy()
        x_rain[:, TP_INDEX] = rain_val
        z_rain = normalize_dynamic_np(x_rain, p)
        expected_z = (math.log1p(rain_val) - 1.0) / 2.0
        assert np.allclose(z_rain[:, TP_INDEX], expected_z, rtol=1e-5, atol=1e-5)
        rec_rain = denormalize_dynamic_np(z_rain, p)
        assert np.allclose(rec_rain[:, TP_INDEX], rain_val, rtol=1e-4, atol=1e-5)


def test_extreme_overflow_and_clipping_bounds() -> None:
    """Verify overflow-safe clamping on extreme normalized predictions."""
    p = _hand_params()
    z_huge = np.full((1, 6, 32, 36), 100.0, dtype=np.float32)
    out_huge = denormalize_dynamic_np(z_huge, p)
    assert np.isfinite(out_huge).all()
    assert float(out_huge[:, 0].max()) == pytest.approx(T2M_MAX_K)
    assert float(out_huge[:, 1].max()) == pytest.approx(math.expm1(10.0), rel=1e-4)

    z_low = np.full((1, 6, 32, 36), -100.0, dtype=np.float32)
    out_low = denormalize_dynamic_np(z_low, p)
    assert np.isfinite(out_low).all()
    assert float(out_low[:, 0].min()) == pytest.approx(T2M_MIN_K)
    assert float(out_low[:, 1].min()) == 0.0
    assert float(out_low[:, 5].min()) == 0.0


def test_phase_advancement_exact_no_leap_adjustment() -> None:
    """Verify exact 2*pi/365 rotation with no Gregorian leap adjustment."""
    doy = 365
    p_init = (math.sin(2.0 * math.pi * doy / 365.0), math.cos(2.0 * math.pi * doy / 365.0))
    p_next = advance_phase(p_init, steps=1)
    expected = (math.sin(2.0 * math.pi * 1 / 365.0), math.cos(2.0 * math.pi * 1 / 365.0))
    assert math.isclose(p_next[0], expected[0], abs_tol=1e-7)
    assert math.isclose(p_next[1], expected[1], abs_tol=1e-7)

    # Multi-step equivalence: 14 single steps == 1 jump of 14 steps
    p_step = p_init
    for _ in range(14):
        p_step = advance_phase(p_step, steps=1)
    p_jump = advance_phase(p_init, steps=14)
    assert math.isclose(p_step[0], p_jump[0], abs_tol=1e-6)
    assert math.isclose(p_step[1], p_jump[1], abs_tol=1e-6)


def _base_physical_history() -> np.ndarray:
    rng = np.random.default_rng(123)
    h = np.zeros((3, 6, 32, 36), dtype=np.float32)
    h[:, 0] = rng.uniform(275.0, 305.0, size=(3, 32, 36))
    h[:, 1] = rng.uniform(0.0, 15.0, size=(3, 32, 36))
    h[:, 2] = rng.normal(0.0, 3.0, size=(3, 32, 36))
    h[:, 3] = rng.normal(0.0, 2.5, size=(3, 32, 36))
    h[:, 4] = rng.uniform(100200.0, 101500.0, size=(3, 32, 36))
    h[:, 5] = rng.uniform(10.0, 55.0, size=(3, 32, 36))
    return h


def test_adversarial_engine_inputs_and_artifacts(tmp_path: Path) -> None:
    """Adversarial inputs: all horizons 1..14, reordered scenarios, immutability, bad types/shapes, corrupt artifacts."""
    eng = load_engine(ARTIFACT_DIR, device="cpu")
    hist = _base_physical_history()
    hist_copy = hist.copy()
    phase = [0.25, -0.9682458]

    # All horizons 1..14
    for s in range(1, 15):
        out = eng.rollout(hist, phase, s)
        assert out.shape == (s, 6, 32, 36)
        assert out.dtype == np.float32
        assert np.isfinite(out).all()

    # Reordered scenario isolation + positive/negative/large valid perturbations
    d_pos = np.zeros((6, 32, 36), dtype=np.float32)
    d_pos[0, 5:10, 5:10] = 5.0
    d_neg = np.zeros((6, 32, 36), dtype=np.float32)
    d_neg[0, 5:10, 5:10] = -5.0
    d_zero = np.zeros((6, 32, 36), dtype=np.float32)

    p_a = eng.rollout(hist, phase, 10, None)
    s_pos = eng.rollout(hist, phase, 10, d_pos)
    s_neg = eng.rollout(hist, phase, 10, d_neg)
    s_zero = eng.rollout(hist, phase, 10, d_zero)
    p_b = eng.rollout(hist, phase, 10, None)

    assert np.array_equal(p_a, p_b)
    assert np.array_equal(p_a, s_zero)
    assert not np.array_equal(s_pos, s_neg)
    assert np.array_equal(hist, hist_copy)

    # Wrong shapes, dtypes, non-finite, invalid phase
    with pytest.raises(ScientificInputError):
        eng.rollout(hist, phase, "10")  # type: ignore[arg-type]
    with pytest.raises(ScientificInputError):
        eng.rollout(hist, [0.0, np.nan], 10)
    with pytest.raises(ScientificInputError):
        eng.rollout(hist, [0.0], 10)
    with pytest.raises(ScientificInputError):
        eng.rollout(hist, phase, 10, np.full((6, 32, 36), np.inf, dtype=np.float32))
    with pytest.raises(ScientificInputError):
        eng.rollout(hist, phase, 10, np.zeros((6, 32, 35), dtype=np.float32))

    # Corrupt artifact hash detection
    bad_art = tmp_path / "artifacts"
    shutil.copytree(ARTIFACT_DIR, bad_art)
    shutil.copytree(REPO_ROOT / "checkpoints", tmp_path / "checkpoints")
    manifest = json.loads((bad_art / "manifest.json").read_text(encoding="utf-8"))
    manifest["checkpoint_sha256"] = "0" * 64
    (bad_art / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ArtifactLoadError, match="SHA256 mismatch"):
        load_engine(bad_art, device="cpu")


def test_f01_temperature_boundary_regression_f32_and_f64() -> None:
    """Regression tests for F01: cold/hot boundaries in float32 & float64 plus engine cold/hot clamp."""
    # Exact and immediately inside boundaries pass in both float32 and float64
    for dtype in (np.float32, np.float64):
        arr = np.zeros((1, 6, 32, 36), dtype=dtype)
        arr[:, 0] = dtype(290.0)
        arr[0, 0, 0, 0] = dtype(T2M_MIN_K)
        arr[0, 0, 0, 1] = dtype(T2M_MIN_K + 0.01)
        arr[0, 0, 0, 2] = dtype(T2M_MAX_K)
        arr[0, 0, 0, 3] = dtype(T2M_MAX_K - 0.01)
        arr[:, 4] = dtype(101000.0)
        validate_physical_output(arr)

        # Immediately outside cold boundary fails
        arr_cold = arr.copy()
        arr_cold[0, 0, 0, 0] = dtype(233.14)
        with pytest.raises(PhysicalStabilityError):
            validate_physical_output(arr_cold)

        # Immediately outside hot boundary fails
        arr_hot = arr.copy()
        arr_hot[0, 0, 0, 2] = dtype(333.16)
        with pytest.raises(PhysicalStabilityError):
            validate_physical_output(arr_hot)

    # Full engine rollout with extreme cold and hot initial histories triggering clamp
    eng = load_engine(ARTIFACT_DIR, device="cpu")
    phase = [0.0, 1.0]
    for temp_k in (233.15, 333.15):
        h_ext = _base_physical_history()
        h_ext[:, 0] = temp_k
        out = eng.rollout(h_ext, phase, 4)
        assert out.dtype == np.float32
        assert np.isfinite(out).all()
        assert float(out[:, 0].min()) >= T2M_MIN_K
        assert float(out[:, 0].max()) <= T2M_MAX_K

