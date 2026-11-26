"""Dilation-3 edge, corner, replicate-padding, and no-wraparound tests for C6-A."""

from __future__ import annotations

import pytest
import torch
import torch.nn.functional as F

from models.multiscale import MultiScaleBranchResCNN, MultiScaleResidualBlock


def _make_grid_inputs(
    height: int = 32,
    width: int = 36,
    seed: int = 21,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    gen = torch.Generator().manual_seed(seed)
    history = torch.randn(1, 3, 6, height, width, generator=gen)
    static = torch.randn(1, 2, height, width, generator=gen)
    phase = torch.randn(1, 2, generator=gen)
    return history, static, phase


def _impulse_diff(
    model: MultiScaleBranchResCNN,
    row: int,
    col: int,
    height: int = 32,
    width: int = 36,
) -> torch.Tensor:
    history, static, phase = _make_grid_inputs(height=height, width=width)
    perturbed = history.clone()
    perturbed[0, -1, 0, row, col] += 2.0
    with torch.no_grad():
        out_base = model(history, static, phase)
        out_pert = model(perturbed, static, phase)
    diff = (out_pert - out_base).abs().max(dim=1).values.squeeze(0)
    assert torch.isfinite(diff).all()
    return diff


def test_c6a_left_and_right_edges_no_west_east_wraparound() -> None:
    torch.manual_seed(0)
    model = MultiScaleBranchResCNN().eval()

    # Left boundary band (col=1): max RF radius is 18 -> cols >= 20 must be identically 0.0
    diff_left = _impulse_diff(model, row=16, col=1)
    assert diff_left[16, 1] > 0.0
    assert diff_left[16, 4] > 0.0
    assert float(diff_left[:, 20:].max().item()) == 0.0
    assert float(diff_left[:, -3:].max().item()) == 0.0

    # Right boundary band (col=34): max RF radius is 18 -> cols <= 15 must be identically 0.0
    diff_right = _impulse_diff(model, row=16, col=34)
    assert diff_right[16, 34] > 0.0
    assert diff_right[16, 31] > 0.0
    assert float(diff_right[:, :16].max().item()) == 0.0
    assert float(diff_right[:, :3].max().item()) == 0.0


def test_c6a_top_and_bottom_edges_no_north_south_wraparound() -> None:
    torch.manual_seed(0)
    model = MultiScaleBranchResCNN().eval()

    # Top boundary band (row=1): max RF radius is 18 -> rows >= 20 must be identically 0.0
    diff_top = _impulse_diff(model, row=1, col=18)
    assert diff_top[1, 18] > 0.0
    assert diff_top[4, 18] > 0.0
    assert float(diff_top[20:, :].max().item()) == 0.0
    assert float(diff_top[-3:, :].max().item()) == 0.0

    # Bottom boundary band (row=30): max RF radius is 18 -> rows <= 11 must be identically 0.0
    diff_bot = _impulse_diff(model, row=30, col=18)
    assert diff_bot[30, 18] > 0.0
    assert diff_bot[27, 18] > 0.0
    assert float(diff_bot[:12, :].max().item()) == 0.0
    assert float(diff_bot[:3, :].max().item()) == 0.0


@pytest.mark.parametrize(
    "row,col,opp_row_slice,opp_col_slice",
    [
        (0, 0, slice(19, 32), slice(19, 36)),
        (2, 2, slice(21, 32), slice(21, 36)),
        (0, 35, slice(19, 32), slice(0, 17)),
        (2, 33, slice(21, 32), slice(0, 15)),
        (31, 0, slice(0, 13), slice(19, 36)),
        (29, 2, slice(0, 11), slice(21, 36)),
        (31, 35, slice(0, 13), slice(0, 17)),
        (29, 33, slice(0, 11), slice(0, 15)),
    ],
)
def test_c6a_corners_and_3cell_bands_no_wraparound(
    row: int,
    col: int,
    opp_row_slice: slice,
    opp_col_slice: slice,
) -> None:
    torch.manual_seed(0)
    model = MultiScaleBranchResCNN().eval()
    diff = _impulse_diff(model, row=row, col=col)
    assert diff[row, col] > 0.0
    assert float(diff[opp_row_slice, opp_col_slice].max().item()) == 0.0


def test_c6a_dilation3_exact_replicate_padding_semantics() -> None:
    """Verify MultiScaleResidualBlock.branch_large matches explicit replicate padding."""
    torch.manual_seed(5)
    block = MultiScaleResidualBlock(channels=48, local_dilation=1, large_dilation=3).eval()
    x = torch.randn(1, 48, 32, 36)

    with torch.no_grad():
        actual = block.branch_large(x)
        x_rep = F.pad(x, (3, 3, 3, 3), mode="replicate")
        expected = F.conv2d(
            x_rep,
            block.branch_large.weight,
            bias=block.branch_large.bias,
            stride=1,
            padding=0,
            dilation=3,
        )
    assert torch.allclose(actual, expected, atol=1e-6)

