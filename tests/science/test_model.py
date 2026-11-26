"""Tests for MonsoonResCNN tensor shapes, gradient flow, and non-periodic boundaries."""

from __future__ import annotations

import torch

from models.transition import MonsoonResCNN


def test_model_forward_shape_and_gradients() -> None:
    model = MonsoonResCNN()
    hist = torch.randn(2, 3, 6, 32, 36, requires_grad=True)
    static = torch.randn(2, 32, 36)
    phase = torch.tensor([[0.5, 0.866], [-0.5, 0.866]], dtype=torch.float32)

    out = model(hist, static, phase)
    assert out.shape == (2, 6, 32, 36)
    assert torch.isfinite(out).all()

    out.square().mean().backward()
    assert hist.grad is not None
    assert torch.isfinite(hist.grad).all()


def test_model_non_periodic_east_west_boundary() -> None:
    """Perturbing the western edge (col 0) must not wrap directly to the eastern edge (col 35) in 1 step."""
    model = MonsoonResCNN(num_blocks=2)
    model.eval()
    hist_a = torch.zeros(1, 3, 6, 32, 36)
    hist_b = hist_a.clone()
    hist_b[:, -1, 0, 16, 0] = 5.0
    static = torch.zeros(2, 32, 36)
    phase = torch.tensor([[0.0, 1.0]], dtype=torch.float32)

    with torch.inference_mode():
        out_a = model(hist_a, static, phase)
        out_b = model(hist_b, static, phase)

    diff = (out_b - out_a).abs()
    assert float(diff[0, :, 16, 35].max()) == 0.0

