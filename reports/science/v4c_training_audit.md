# V4-C Training Pipeline Audit & C1 Experiment Preparation

## 1. Existing Architecture & Data Flow
- **Model:** `MonsoonResCNN` ([models/transition.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/models/transition.py)) — `179,286` trainable parameters (`hidden_channels=48`, `num_blocks=4`, `padding_mode="replicate"`, per-pixel `ChannelLayerNorm` with zero instantaneous spatial coupling).
- **End-to-End Flow:**
  1. Raw NetCDF `[time, 6, 32, 36]` (`float32`, physical units) → split strictly into `2005–2017` train / `2018–2019` val / `2020–2021` test (sealed).
  2. `fit_transform_params` ([inference/transforms.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/inference/transforms.py)) fits `log1p(clip(tp, 0))` + z-score mean/std on `2005–2017` only.
  3. `MonsoonWindowDataset` ([training/dataset.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/training/dataset.py)) yields `hist [3, 6, 32, 36]`, `targets [H, 6, 32, 36]`, `step_phases [H, 2]`.
  4. `_run_epoch` ([training/train.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/training/train.py)) feeds `hist` + normalized `static [2, 32, 36]` + `step_phases[:, k]` into `model`, predicts `pred [B, 6, 32, 36]`, and slides the 3-day window.

---

## 2. Answers to the 10 Audit Questions
1. **Autoregressive rollout:** **Yes.** `_run_epoch` loops `k in range(horizon)` and updates `cur_hist = torch.cat([cur_hist[:, 1:], pred.unsqueeze(1)], dim=1)` (oldest-first, zero future targets).
2. **Multi-step loss:** **Yes.** `loss = torch.stack(step_losses).mean()` averages `compute_step_loss` across all `horizon` recursively predicted steps.
3. **Gradient flow (BPTT):** **Yes.** Full backpropagation through time across all `horizon` steps; no `.detach()`, `no_grad()`, or NumPy conversion inside `_run_epoch` (verified by `test_gradient_flow_from_later_rollout_steps_to_earlier_predictions`).
4. **Teacher forcing / scheduled sampling:** **Pure free-running autoregressive rollout** (0% teacher forcing, no scheduled sampling).
5. **Physical vs. normalized-space consistency:** Training operates in normalized `log1p(tp)` + z-score space; `inference/rollout.py` feeds `next_norm` identically during rollout and applies `denormalize_dynamic_np` (`tp >= 0`, `tcwv >= 0`, `t2m in [233.15, 333.15] K`) at output.
6. **Rainfall smoothing risk:** Baseline `tp_l1` in standardized `log1p` space under-weights heavy-rain spatial variance (`v35_metrics.json`: Day-4 `tp` variance ratio `0.210`). C1 adds configurable `tp_var: 0.05` ([training/losses.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/training/losses.py)) to test whether matching per-sample spatial variance improves heavy-rain retention without artificial sharpening.
7. **Train/inference math consistency:** Consistent (`2π/365` phase; `dataset.py` uses `dayofyear`, which differs from `2π/365` rotation only on Dec 31 of leap years).
8. **Determinism & reproducibility:** Fixed via `set_deterministic_seed` + per-stage `torch.Generator().manual_seed(seed + stage_idx)` in `DataLoader`.
9. **RTX 4060 / Hardware feasibility:** Host has an `NVIDIA GeForce RTX 4060 Laptop GPU (8188 MiB, driver 617.42)` + `28` CPU cores, but `..\monsoon-venv` currently has `torch 2.15.0+cpu` (`cuda_avail: False`). On CPU (`v4c_compute_profile.json`), the full `1→2→4→8→10` C1 curriculum (`22` epochs, `batch_size=32`) is estimated at **`37.22 minutes`** (`h=1: 127.4 ms/step`, `h=10: 1571.9 ms/step`, all gradients finite). Installing a CUDA PyTorch wheel in a separate training venv would accelerate this significantly on the RTX 4060.
10. **Required pre-C1 fixes:** Fixed **two** verified defects in `training/train.py` before C1:
    - Added `save_training_checkpoint` / `load_training_checkpoint` (model, optimizer, scheduler, stage, epoch, global_step, RNGs) and `CosineAnnealingLR`.
    - Added configurable `checkpoint_out_dir` / `artifacts_out_dir` so C1 writes to `checkpoints/candidates/c1/` and **never** overwrites H1 `checkpoints/model.pt` (`b27bcf19ee324ed5ba478bf7b929b65ed6579d920f21cea508f47e5c91c7fc9a`).

---

## 3. Deliverables & Verification
- [configs/ml/c1.yaml](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/configs/ml/c1.yaml) — Reproducible `1→2→4→8→10` curriculum config (`checkpoints/candidates/c1/`)
- [reports/science/v4c_compute_profile.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/v4c_compute_profile.json) — Measured step timings, memory, gradient finiteness, and `37.22 min` CPU runtime estimate
- [scripts/science/profile_compute.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/scripts/science/profile_compute.py) — Compute benchmark script
- [tests/science/test_training.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/tests/science/test_training.py) — 5 new training/BPTT/resume/immutability tests
- **Ruff:** `All checks passed!`
- **Tests:** `45 passed in 9.04s` (`tests/science`)
- **H1 Checkpoint:** `b27bcf19ee324ed5ba478bf7b929b65ed6579d920f21cea508f47e5c91c7fc9a` (preserved untouched)

