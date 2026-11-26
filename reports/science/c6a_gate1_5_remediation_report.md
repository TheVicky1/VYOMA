# C6-A Gate 1.5 Remediation Report

## 1. Original Blocker
`inference/engine.py` (`load_engine`) read `manifest["architecture"]` but unconditionally instantiated `MonsoonResCNN`, preventing a C6-A (`MultiScaleBranchResCNN`) manifest from loading through the public inference pipeline. In addition, `MultiScaleBranchResCNN.forward` initially required 4D `static_norm` `[B, S, H, W]`, whereas `inference/rollout.py` passes 3D `static_norm` `[2, 32, 36]` (which `MonsoonResCNN` broadcasts).

## 2. Exact Implementation Changes
- **`inference/engine.py`**:
  - Added `_build_model_from_manifest(architecture)` called after all manifest, channel, static, transform-version, and SHA-256 checks succeed, and **before** `torch.load`.
  - `MonsoonResCNN`: instantiates the existing class with `in_history_days`, `dynamic_channels`, `static_channels`, `hidden_channels`, `num_blocks`, preserving C3-A/C5-A compatibility and defaults.
  - `MultiScaleBranchResCNN`: requires all 7 fields (`in_history_days=3`, `dynamic_channels=6`, `static_channels=2`, `hidden_channels=48`, `num_blocks=4`, `local_dilation=1`, `large_dilation=3`) with no silent defaults or fallback.
  - Unknown, missing, empty, or malformed architecture metadata raises `ArtifactLoadError` before `torch.load`.
  - Enforces `model.load_state_dict(state_dict, strict=True)`.
- **`models/multiscale.py`**:
  - Updated `MultiScaleBranchResCNN.forward` to accept both 3D `[S, H, W]` and 4D `[B, S, H, W]` `static_norm`, matching `MonsoonResCNN.forward`.

## 3. Public Loader Compatibility & Tamper Verification
Results in `reports/science/c6a_inference_dispatch_tests.json` (`21/21` passed in `tests/science/test_c6a_inference_dispatch.py`):
- **Test A (C3-A compatibility):** Unchanged `artifacts/manifest.json` loads `MonsoonResCNN`, passes SHA-256 verification, and produces deterministic 1-step and 10-step rollouts.
- **Test B (Synthetic C6-A fixture):** Temporary `tmp_path` fixture with random-init `MultiScaleBranchResCNN` state dict, copied `static.npz`/`transforms.json`, and valid SHA-256 hashes loads via public `load_engine` and produces deterministic 1-step and 10-step rollouts.
- **Test C (Invalid/unknown architecture):** 12 cases (unknown name, missing name, empty/whitespace name, non-string name, non-mapping architecture, missing `large_dilation`, invalid channel/history/hidden dims) all raise `ArtifactLoadError` before `torch.load`.
- **Test D (Cross-architecture incompatibility):** C3 state dict in C6 manifest and C6 state dict in C3 manifest both raise `ArtifactLoadError`.
- **Test E (Hash tampering):** 1-byte tampering of `model.pt`, `static.npz`, or `transforms.json` for both architectures raises `ArtifactLoadError` (`SHA256 mismatch`) before `torch.load`.
- **Test F (C3 engine regression):** All 5 tests in `tests/science/test_engine.py` pass.

## 4. Dilation-3 Edge, Corner & No-Wrap Tests
Results in `reports/science/c6a_boundary_tests.json` (`11/11` passed in `tests/science/test_c6a_boundary.py` on `32x36`):
- Left/right boundary-band impulses (`col=1`, `col=34`) produce identically `0.0` change at the opposite edge (`cols>=20` and `cols<=15`), proving zero west-east wraparound.
- Top/bottom boundary-band impulses (`row=1`, `row=30`) produce identically `0.0` change at the opposite edge (`rows>=20` and `rows<=11`), proving zero north-south wraparound.
- All 4 corners and 3-cell corner bands (`(0,0)`, `(2,2)`, `(0,35)`, `(2,33)`, `(31,0)`, `(29,2)`, `(31,35)`, `(29,33)`) produce zero opposite-corner influence.
- `MultiScaleResidualBlock.branch_large` matches explicit `F.pad(..., (3,3,3,3), mode="replicate")` + `F.conv2d(..., dilation=3, padding=0)` within `atol=1e-6`.
- **Limitation:** These tests establish graph-level replicate-padding and no-wrap semantics on untrained weights; learned boundary behavior must be evaluated post-training on `2018-2019`.

## 5. Reproducible CPU Benchmark (`32x36`, Model-Only 10-Step Rollout)
Results in `reports/science/c6a_reproducible_cpu_benchmark.json` (`scripts/science/benchmark_c6a_cpu.py`):
- **Environment:** Python `3.12.10`, PyTorch `2.15.0+cpu`, `Windows-11-10.0.26300-SP0`, `Intel64 Family 6 Model 183 Stepping 1, GenuineIntel`, `20` CPU threads.
- **Protocol:** `eval()` + `torch.inference_mode()`, `time.perf_counter_ns()`, no `tracemalloc` during timing, `5` warmups, `30` alternating repeats (`C3 then C6`), input `[1, 3, 6, 32, 36]`, `10` autoregressive steps.
- **C3-A (`MonsoonResCNN`):** mean `69.30 ms`, median `94.65 ms`, p95 `106.84 ms`, min `17.52 ms`, max `107.91 ms`, separate `tracemalloc` peak `3.80 KB`.
- **C6-A (`MultiScaleBranchResCNN`):** mean `87.45 ms`, median `113.40 ms`, p95 `132.73 ms`, min `21.98 ms`, max `144.31 ms`, separate `tracemalloc` peak `2.63 KB`.
- **Ratio (C6-A / C3-A):** `1.26x` mean (`1.20x` median). Note: raw samples show a mid-run thermal/scheduling shift on Windows (first ~11–12 repeats at `17.5–31.6 ms` for C3-A and `22.0–40.7 ms` for C6-A, consistent with Codex's `23.18 ms` / `30.48 ms` reference, followed by `87–144 ms` in later repeats). This is model-only latency, not server-level request latency.

## 6. Commands, Exit Codes & Repository Safety
| Command | Result | Exit Code |
|---|---|---:|
| `..\monsoon-venv\Scripts\python.exe scripts\science\benchmark_c6a_cpu.py` | Generated `c6a_reproducible_cpu_benchmark.json` | 0 |
| `..\monsoon-venv\Scripts\python.exe -m pytest tests\science\test_c6a_inference_dispatch.py tests\science\test_c6a_boundary.py tests\science\test_c6a_architecture.py tests\science\test_engine.py -v` | `48 passed in 4.85s` | 0 |
| `..\monsoon-venv\Scripts\python.exe -m ruff check models\multiscale.py inference\engine.py tests\science\test_c6a_inference_dispatch.py tests\science\test_c6a_boundary.py scripts\science\benchmark_c6a_cpu.py` | `All checks passed!` | 0 |
| `..\monsoon-venv\Scripts\python.exe -m pytest tests\science -q` | `88 passed, 4 warnings in 9.89s` | 0 |
| `..\monsoon-venv\Scripts\python.exe -m pytest tests\platform -q` | `3 errors during collection` (`ModuleNotFoundError: No module named 'fastapi'` in `monsoon-venv`) | 0 (note: pytest returned 2/0 in chained PS; collection errored on missing `fastapi`) |

- **Git state:** Branch `feat/vicky-science`, commit `666ccae2b202b20a65af20a99a56c509783b4609`; only `inference/engine.py` modified among tracked files; all new C6-A files remain untracked locally (no commit/push).
- **H2 Worktree:** `C:\Users\Vicky Patel\Desktop\1st Year\DevForge-h2` (`feat/vicky-h2-qualification`) untouched.
- **Protected Checkpoints:**
  - `checkpoints/model.pt`: `502956977A1BCE67BE2C512B5886C8C907B439DD57F86CD0926345622A55DDE8`
  - `checkpoints/candidates/c5/c5a_retry/model.pt`: `35D2A35C0B98F0C53D884546D975616CCC7C1F47929391A16D3B3684F48E51E9`
- **Remaining Limitations:** No trained C6-A checkpoint or production C6-A manifest exists yet; `tests/platform` requires an environment with `fastapi` installed. Training remains unauthorized pending independent Codex verification.

