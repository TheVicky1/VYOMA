"""Isolated technical verification tests for C6-A MultiScaleBranchResCNN."""

from __future__ import annotations

from pathlib import Path

import pytest
import torch

from models.multiscale import MultiScaleBranchResCNN, MultiScaleResidualBlock
from models.transition import MonsoonResCNN


def _make_inputs(
    batch_size: int = 2,
    height: int = 33,
    width: int = 33,
    seed: int = 42,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    gen = torch.Generator().manual_seed(seed)
    history = torch.randn(batch_size, 3, 6, height, width, generator=gen)
    static = torch.randn(batch_size, 2, height, width, generator=gen)
    phase = torch.randn(batch_size, 2, generator=gen)
    return history, static, phase


@pytest.mark.parametrize("batch_size", [1, 2, 4])
def test_c6a_io_contract_and_batch_sizes(batch_size: int) -> None:
    torch.manual_seed(0)
    model = MultiScaleBranchResCNN().eval()
    history, static, phase = _make_inputs(batch_size=batch_size, height=33, width=33)
    with torch.no_grad():
        out = model(history, static, phase)
    assert out.shape == (batch_size, 6, 33, 33)
    assert out.dtype == history.dtype
    assert torch.isfinite(out).all()


def test_c6a_input_validation_errors() -> None:
    model = MultiScaleBranchResCNN().eval()
    history, static, phase = _make_inputs(batch_size=2, height=33, width=33)

    with pytest.raises(ValueError, match="history_norm must be 5D"):
        model(history[:, 0], static, phase)
    with pytest.raises(ValueError, match="static_norm expected"):
        model(history, static[:, :1], phase)
    with pytest.raises(ValueError, match="phase_sincos must be 2D"):
        model(history, static, phase[:, :1])
    with pytest.raises(ValueError, match="even integer"):
        MultiScaleResidualBlock(channels=47)


def test_c6a_parameter_parity_with_monsoon_rescnn() -> None:
    baseline = MonsoonResCNN()
    candidate = MultiScaleBranchResCNN()
    base_params = sum(p.numel() for p in baseline.parameters())
    cand_params = sum(p.numel() for p in candidate.parameters())
    assert base_params == 179_286
    assert cand_params == 179_286
    assert cand_params == base_params


def test_c6a_receptive_field_37x37_empirical_support() -> None:
    """Verify exact 37x37 (radius 18) receptive field on a 45x45 grid."""
    torch.manual_seed(7)
    model = MultiScaleBranchResCNN().eval()
    history, static, phase = _make_inputs(batch_size=1, height=45, width=45, seed=7)
    perturbed = history.clone()
    perturbed[0, -1, 0, 22, 22] += 1.0

    with torch.no_grad():
        out_base = model(history, static, phase)
        out_pert = model(perturbed, static, phase)

    diff = (out_pert - out_base).abs().max(dim=1).values.squeeze(0)
    # Center perturbation must propagate beyond baseline radius 10 (up to radius 18)
    assert diff[22, 22 + 15] > 0.0
    assert diff[22, 22 + 18] > 0.0
    # Outside radius 18 (Chebyshev distance >= 19), support must be identically zero
    assert diff[22, 22 + 19] == 0.0
    assert diff[22 + 19, 22] == 0.0


def test_c6a_finite_gradients_across_all_branches() -> None:
    torch.manual_seed(11)
    model = MultiScaleBranchResCNN().train()
    history, static, phase = _make_inputs(batch_size=2, height=33, width=33, seed=11)
    target = torch.randn(2, 6, 33, 33)

    out = model(history, static, phase)
    loss = torch.nn.functional.mse_loss(out, target)
    loss.backward()

    local_grads = []
    large_grads = []
    conv2_grads = []
    for name, param in model.named_parameters():
        assert param.grad is not None, f"Missing gradient for {name}"
        assert torch.isfinite(param.grad).all(), f"Non-finite gradient for {name}"
        if "branch_local.weight" in name:
            local_grads.append(param.grad.abs().mean().item())
        elif "branch_large.weight" in name:
            large_grads.append(param.grad.abs().mean().item())
        elif "conv2.weight" in name:
            conv2_grads.append(param.grad.abs().mean().item())

    assert len(local_grads) == 4
    assert len(large_grads) == 4
    assert len(conv2_grads) == 4
    assert all(g > 0.0 for g in local_grads)
    assert all(g > 0.0 for g in large_grads)
    assert all(g > 0.0 for g in conv2_grads)


def test_c6a_determinism_in_eval_mode() -> None:
    torch.manual_seed(13)
    model = MultiScaleBranchResCNN().eval()
    history, static, phase = _make_inputs(batch_size=2, height=33, width=33, seed=13)
    with torch.no_grad():
        out1 = model(history, static, phase)
        out2 = model(history, static, phase)
    max_diff = (out1 - out2).abs().max().item()
    assert max_diff == 0.0


def test_c6a_replicate_padding_and_boundary_behavior() -> None:
    model = MultiScaleBranchResCNN().eval()
    conv_layers = [m for m in model.modules() if isinstance(m, torch.nn.Conv2d)]
    assert len(conv_layers) == 14
    assert all(conv.padding_mode == "replicate" for conv in conv_layers)

    # Constant spatial input must yield spatially constant output under replicate padding
    history = torch.ones(1, 3, 6, 33, 33) * 0.25
    static = torch.ones(1, 2, 33, 33) * -0.5
    phase = torch.tensor([[0.6, 0.8]])
    with torch.no_grad():
        out = model(history, static, phase)
    spatial_std = out.std(dim=(-2, -1)).max().item()
    assert spatial_std < 1e-6


def test_c6a_checkpoint_incompatibility_with_c3a_state_dict() -> None:
    ckpt_path = Path("checkpoints/model.pt")
    if not ckpt_path.exists():
        pytest.skip("Baseline checkpoint checkpoints/model.pt not present")
    payload = torch.load(ckpt_path, map_location="cpu", weights_only=True)
    state_dict = payload["model_state_dict"] if "model_state_dict" in payload else payload
    candidate = MultiScaleBranchResCNN()
    with pytest.raises(RuntimeError):
        candidate.load_state_dict(state_dict, strict=True)


def test_c6a_autoregressive_rollout_semantics() -> None:
    """Verify MultiScaleBranchResCNN works in a 10-step autoregressive rollout loop."""
    torch.manual_seed(19)
    model = MultiScaleBranchResCNN().eval()
    history, static, phase = _make_inputs(batch_size=1, height=33, width=33, seed=19)
    cur_hist = history.clone()
    with torch.no_grad():
        for _ in range(10):
            nxt = model(cur_hist, static, phase)
            assert nxt.shape == (1, 6, 33, 33)
            assert torch.isfinite(nxt).all()
            cur_hist = torch.cat([cur_hist[:, 1:], nxt.unsqueeze(1)], dim=1)

