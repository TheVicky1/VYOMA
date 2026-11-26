"""Tests for reversible physical <-> model-space transforms and seasonal phase recurrence."""

from __future__ import annotations

import math
import numpy as np

from inference.transforms import (
    T2M_MAX_K,
    T2M_MIN_K,
    advance_phase,
    denormalize_dynamic_np,
    fit_transform_params,
    normalize_dynamic_np,
)


def test_transform_round_trip_and_bounds() -> None:
    rng = np.random.default_rng(0)
    train_data = np.zeros((20, 6, 32, 36), dtype=np.float32)
    train_data[:, 0] = rng.uniform(260.0, 310.0, size=(20, 32, 36))
    train_data[:, 1] = rng.exponential(4.0, size=(20, 32, 36))
    train_data[:, 2] = rng.normal(0.0, 3.0, size=(20, 32, 36))
    train_data[:, 3] = rng.normal(0.0, 2.5, size=(20, 32, 36))
    train_data[:, 4] = rng.normal(101100.0, 500.0, size=(20, 32, 36))
    train_data[:, 5] = rng.uniform(5.0, 60.0, size=(20, 32, 36))
    static = rng.uniform(0.0, 1.0, size=(2, 32, 36)).astype(np.float32)

    params = fit_transform_params(train_data, static)
    x_norm = normalize_dynamic_np(train_data[:2], params)
    x_rec = denormalize_dynamic_np(x_norm, params)

    assert np.allclose(x_rec, train_data[:2], rtol=1e-4, atol=1e-3)
    assert float(x_rec[:, 1].min()) >= 0.0
    assert float(x_rec[:, 5].min()) >= 0.0
    assert float(x_rec[:, 0].min()) >= T2M_MIN_K
    assert float(x_rec[:, 0].max()) <= T2M_MAX_K


def test_denormalize_enforces_physical_bounds() -> None:
    train_data = np.ones((5, 6, 32, 36), dtype=np.float32)
    train_data[:, 0] = 290.0
    train_data[:, 4] = 101000.0
    static = np.ones((2, 32, 36), dtype=np.float32)
    params = fit_transform_params(train_data, static)

    extreme_norm = np.full((1, 6, 32, 36), -100.0, dtype=np.float32)
    out = denormalize_dynamic_np(extreme_norm, params)
    assert float(out[:, 0].min()) >= T2M_MIN_K
    assert float(out[:, 1].min()) >= 0.0
    assert float(out[:, 5].min()) >= 0.0


def test_phase_advances_365_cycle() -> None:
    p0 = (0.0, 1.0)
    p365 = p0
    for _ in range(365):
        p365 = advance_phase(p365, steps=1)
    assert math.isclose(p365[0], p0[0], abs_tol=1e-5)
    assert math.isclose(p365[1], p0[1], abs_tol=1e-5)

