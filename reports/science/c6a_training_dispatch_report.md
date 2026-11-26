# C6-A Gate 2 — Training Architecture Dispatch & Configuration Report

**Status:** `READY FOR INDEPENDENT AUDIT`  
**Training Executed:** No (no model trained, no C6-A checkpoint created, sealed `2020-2021` test split not accessed).

## 1. Exact Files Changed & Added
- Modified (tracked): `training/train.py` (alongside `inference/engine.py` from Gate 1.5).
- Created (untracked): `configs/ml/model_c6a.yaml`, `configs/ml/c6a.yaml`, `tests/science/test_c6a_training_dispatch.py`, and Gate 2 reports under `reports/science/`.
- Unmodified protected configs: `configs/ml/c3a.yaml`, `configs/ml/c5a.yaml`, `configs/ml/c5a_retry.yaml`, `configs/ml/model.yaml`, `configs/ml/data.yaml`.

## 2. Training Architecture Factory (`training/train.py`)
`build_training_model(model_cfg)` replaces unconditional `MonsoonResCNN(...)` construction in `train_and_export`:
- **`MonsoonResCNN`**: Preserves existing C3-A/C5-A `configs/ml/model.yaml` construction (`in_history_days`, `dynamic_channels`, `static_channels`, `hidden_channels`, `num_blocks`) and rejects C6-specific `local_dilation` / `large_dilation` fields.
- **`MultiScaleBranchResCNN`**: Requires all 7 approved fields (`in_history_days=3`, `dynamic_channels=6`, `static_channels=2`, `hidden_channels=48`, `num_blocks=4`, `local_dilation=1`, `large_dilation=3`), validates optional metadata (`phase_dims=2`, `kernel_size=3`, `padding_mode="replicate"`, `predict_residual=True`), and verifies instantiated class and exact parameter count (`179,286`).
- **Invalid/Unknown Names**: Missing, empty, non-string, or unknown `architecture.name` raises `ValueError` before opening `india_climate_train.nc` or entering the training loop.
- **Checkpoint Identity**: `save_training_checkpoint` records `architecture_name`, `architecture`, and `parameter_count` in metadata; `load_training_checkpoint` rejects cross-architecture resume mismatches. Saved `manifest.json` preserves `architecture` with all 7 C6-A fields required by `inference/engine.py`.

## 3. Dedicated C6-A Configuration & Comparison vs C3-A / C5-A
- `configs/ml/model_c6a.yaml`: `MultiScaleBranchResCNN` (`3, 6, 2, 48, 4, local_dilation=1, large_dilation=3`, `179,286` params).
- `configs/ml/c6a.yaml`: Exact match to `configs/ml/c3a.yaml` for `seed=42`, `deterministic=true`, `AdamW(lr=0.001, weight_decay=0.0001)`, `CosineAnnealingLR(per_stage=true)`, `batch_size=32`, `grad_clip_norm=1.0`, `stage1_epochs=6`, `rollout_curriculum` (`2@4, 4@4, 8@8, 10@8`), and `loss_weights` (`1.0 / 0.15 / 0.10 / 0.05`, `step_weighting="uniform"`). (`c5a_retry.yaml` differs via `channel_weights=[1.10, 1.0, 1.0, 1.0, 1.0, 1.0]`.)
- **Protocol representation note:** `c3a.yaml` and `c6a.yaml` include `early_stopping_patience: 3` and `checkpoint_interval_epochs: 1`, while `training/train.py` runs all epochs per stage and saves a resume checkpoint per stage; this existing behavior was preserved unchanged.

## 4. Artifact-Path Isolation Evidence
- `configs/ml/c6a.yaml` targets `checkpoints/candidates/c6/c6a` and `artifacts/candidates/c6/c6a`.
- `train_and_export` explicitly refuses `checkpoint_out_dir=None`, `artifacts_out_dir=None`, or any collision with `checkpoints/`, `artifacts/`, `c3/c3a`, or `c5/c5a_retry` for non-baseline architectures before opening data.
- No production C6-A manifest or trained checkpoint was created.

## 5. Verification Results
| Check | Result | Exit Code |
|---|---|---:|
| `..\monsoon-venv\Scripts\python.exe -m pytest tests\science\test_c6a_training_dispatch.py tests\science\test_training.py -v` | `19 passed, 2 warnings in 4.50s` | 0 |
| `..\monsoon-venv\Scripts\python.exe -m ruff check training\train.py tests\science\test_c6a_training_dispatch.py` | `All checks passed!` | 0 |
| `..\monsoon-venv\Scripts\python.exe -m pytest tests\science -q` | `102 passed, 4 warnings in 9.69s` | 0 |

- **Platform tests limitation:** `tests/platform` failed collection (3 errors: `No module named 'fastapi'`) in the science-only `monsoon-venv` CPU environment; no packages were installed.
- **Git & Worktree Identity:** `C:\Users\Vicky Patel\Desktop\1st Year\DevForge`, branch `feat/vicky-science`, commit `666ccae2b202b20a65af20a99a56c509783b4609`; `git diff --name-only` shows only `inference/engine.py` and `training/train.py`; `DevForge-h2` (`feat/vicky-h2-qualification`) untouched.
- **Protected Checkpoint Hashes (Before & After):**
  - `checkpoints/model.pt`: `502956977A1BCE67BE2C512B5886C8C907B439DD57F86CD0926345622A55DDE8`
  - `checkpoints/candidates/c5/c5a_retry/model.pt`: `35D2A35C0B98F0C53D884546D975616CCC7C1F47929391A16D3B3684F48E51E9`

