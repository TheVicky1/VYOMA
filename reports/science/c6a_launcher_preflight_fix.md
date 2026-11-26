# C6-A launcher preflight fix

## Root cause

`scripts/science/train_c3.py` retained the historical H1 expected SHA-256
`b27bcf...` in `FROZEN_HASHES`, while the approved protected root checkpoint
`checkpoints/model.pt` is the C3-A checkpoint with SHA-256
`502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`.
The launcher correctly refused to proceed because its immutable expected value
was stale.

## Exact changes

Only `scripts/science/train_c3.py` was changed.

1. The expected SHA-256 for the existing protected `checkpoints/model.pt` was
   updated to the approved C3-A value above.  The frozen-hash check remains
   mandatory; no hash verification was removed or relaxed.
2. Added `--preflight-only`, which performs CUDA availability, frozen-asset
   hashes, configuration loading, architecture construction/parameter count,
   output collision checks, and then exits before opening the dataset or
   invoking training.

This is smaller and safer than a separate C6 launcher: it reuses the
established preflight and preserves its safeguards.

## Actual preflight

Command:

```powershell
..\monsoon-gpu-venv\Scripts\python.exe scripts\science\train_c3.py --config configs\ml\c6a.yaml --preflight-only
```

Result: exit code 0.  CUDA, the three frozen assets, C6-A configuration,
`MultiScaleBranchResCNN` architecture, its 179,286 trainable parameters, and
the dedicated C6 output paths were verified.  The command reports that no
dataset was opened and no training started.

Focused regressions also passed: `tests/science/test_c6a_training_dispatch.py`,
`tests/science/test_training.py`, and
`tests/science/test_c6a_inference_dispatch.py` completed **40 passed**.  Ruff
completed with `All checks passed!` for the launcher, training dispatch, and
its C6-A training tests.

## Protected artifacts and paths

* C3-A `checkpoints/model.pt`:
  `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`.
* C5-A `checkpoints/candidates/c5/c5a_retry/model.pt`:
  `35d2a35c0b98f0c53d884546d975616ccc7c1f47929391a16d3b3684f48e51e9`.
* C6-A outputs: `checkpoints/candidates/c6/c6a` and
  `artifacts/candidates/c6/c6a` only.

No checkpoint, production manifest, C3/C5 configuration, H2 worktree, or
sealed 2020--2021 partition was modified or evaluated.  Training was not run.

## Git state

The repository remains on `feat/vicky-science` at
`666ccae2b202b20a65af20a99a56c509783b4609`, with pre-existing user changes
preserved.  This task adds the launcher change and this report only.
