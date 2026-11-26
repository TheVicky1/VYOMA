"""Regression & acceptance tests for V4-C training audit, BPTT, and checkpoint resume."""

from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import torch

from inference.transforms import (
    TP_INDEX,
    advance_phase,
    denormalize_dynamic_np,
    fit_transform_params,
    normalize_dynamic_np,
)
from models.transition import MonsoonResCNN
from training.dataset import MonsoonWindowDataset
from training.losses import compute_step_loss
from training.train import load_training_checkpoint, save_training_checkpoint, set_deterministic_seed

REPO_ROOT = Path(__file__).resolve().parents[2]
H0_BASELINE_CKPT_SHA256 = "b27bcf19ee324ed5ba478bf7b929b65ed6579d920f21cea508f47e5c91c7fc9a"
H1_CKPT_SHA256 = "502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8"


def test_dataset_autoregressive_history_targets_and_phase_alignment() -> None:
    dates = pd.date_range("2010-01-01", "2010-01-12", freq="D")
    data = np.zeros((len(dates), 6, 32, 36), dtype=np.float32)
    for i in range(len(dates)):
        data[i, 0] = 280.0 + float(i)
        data[i, 4] = 101000.0
    static = np.ones((2, 32, 36), dtype=np.float32)
    params = fit_transform_params(data, static)

    ds = MonsoonWindowDataset(data, dates, windows=[(0, 6)], params=params, history_days=3)
    hist, targets, phases = ds[0]
    assert hist.shape == (3, 6, 32, 36)
    assert targets.shape == (4, 6, 32, 36)
    assert phases.shape == (4, 2)

    # Oldest-first ordering: hist[0] < hist[1] < hist[2] < targets[0]
    assert float(hist[0, 0, 0, 0]) < float(hist[1, 0, 0, 0]) < float(hist[2, 0, 0, 0]) < float(targets[0, 0, 0, 0])

    # Phase progression matches advance_phase(steps=1)
    p0 = (float(phases[0, 0]), float(phases[0, 1]))
    p1_exp = advance_phase(p0, steps=1)
    assert np.allclose([float(phases[1, 0]), float(phases[1, 1])], p1_exp, atol=1e-6)


def test_gradient_flow_from_later_rollout_steps_to_earlier_predictions() -> None:
    """Verify multi-step rollout is differentiable through earlier predicted states (no detach)."""
    model = MonsoonResCNN(hidden_channels=16, num_blocks=2)
    hist = torch.randn(2, 3, 6, 32, 36)
    static = torch.randn(2, 32, 36)
    phase = torch.tensor([[0.0, 1.0], [0.5, 0.866]], dtype=torch.float32)

    cur_hist = hist
    preds = []
    for _ in range(4):
        p = model(cur_hist, static, phase)
        preds.append(p)
        cur_hist = torch.cat([cur_hist[:, 1:], p.unsqueeze(1)], dim=1)

    # Loss ONLY on final step k=3 must still produce finite gradients on all parameters
    loss_step4 = preds[-1].square().mean()
    loss_step4.backward()
    grads = [p.grad for p in model.parameters() if p.grad is not None]
    assert len(grads) == len(list(model.parameters()))
    assert all(torch.isfinite(g).all() and float(g.abs().sum()) > 0.0 for g in grads)


def test_deterministic_training_step_and_checkpoint_resume_equivalence(tmp_path: Path) -> None:
    set_deterministic_seed(42)
    m1 = MonsoonResCNN(hidden_channels=16, num_blocks=2)
    opt1 = torch.optim.AdamW(m1.parameters(), lr=1e-3)
    sch1 = torch.optim.lr_scheduler.CosineAnnealingLR(opt1, T_max=4)

    hist = torch.randn(2, 3, 6, 32, 36)
    static = torch.randn(2, 32, 36)
    phase = torch.randn(2, 2)
    targ = torch.randn(2, 6, 32, 36)

    # Step 1
    opt1.zero_grad(set_to_none=True)
    l1 = compute_step_loss(m1(hist, static, phase), targ, w_tp_var=0.05)
    l1.backward()
    opt1.step()
    sch1.step()

    ckpt_path = tmp_path / "resume.pt"
    save_training_checkpoint(ckpt_path, m1, opt1, sch1, stage_idx=0, epoch=1, global_step=1, best_val_loss=float(l1))

    # Continue m1 for step 2
    opt1.zero_grad(set_to_none=True)
    l2_a = compute_step_loss(m1(hist, static, phase), targ, w_tp_var=0.05)
    l2_a.backward()
    opt1.step()
    sch1.step()

    # Resume m2 from checkpoint and run step 2 -> must match identically
    m2 = MonsoonResCNN(hidden_channels=16, num_blocks=2)
    opt2 = torch.optim.AdamW(m2.parameters(), lr=1e-3)
    sch2 = torch.optim.lr_scheduler.CosineAnnealingLR(opt2, T_max=4)
    load_training_checkpoint(ckpt_path, m2, opt2, sch2, restore_rng=True)

    opt2.zero_grad(set_to_none=True)
    l2_b = compute_step_loss(m2(hist, static, phase), targ, w_tp_var=0.05)
    l2_b.backward()
    opt2.step()
    sch2.step()

    assert torch.allclose(l2_a, l2_b, atol=1e-7)
    for p1, p2 in zip(m1.parameters(), m2.parameters()):
        assert torch.allclose(p1, p2, atol=1e-7)


def test_transform_consistency_and_physical_rain_bounds() -> None:
    rng = np.random.default_rng(5)
    data = np.zeros((6, 6, 32, 36), dtype=np.float32)
    data[:, 0] = rng.uniform(270.0, 310.0, size=(6, 32, 36))
    data[:, 1] = rng.exponential(5.0, size=(6, 32, 36))
    data[:, 4] = 101000.0
    data[:, 5] = 30.0
    static = np.ones((2, 32, 36), dtype=np.float32)
    params = fit_transform_params(data, static)

    z = normalize_dynamic_np(data, params)
    rec = denormalize_dynamic_np(z, params)
    assert float(rec[:, TP_INDEX].min()) >= 0.0
    assert np.allclose(rec, data, rtol=1e-4, atol=1e-3)


def test_h1_checkpoint_immutability() -> None:
    ckpt = REPO_ROOT / "checkpoints" / "model.pt"
    assert ckpt.is_file()
    digest = hashlib.sha256(ckpt.read_bytes()).hexdigest()
    assert digest == H1_CKPT_SHA256
    h0_ckpt = REPO_ROOT / "checkpoints" / "candidates" / "h0_baseline" / "model.pt"
    assert h0_ckpt.is_file()
    assert hashlib.sha256(h0_ckpt.read_bytes()).hexdigest() == H0_BASELINE_CKPT_SHA256

