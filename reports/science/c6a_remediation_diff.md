# C6-A Gate 1.5 Remediation Diff Summary

## Tracked Files Modified
1. `inference/engine.py`
   - Added `_APPROVED_C6A_CONFIG`, `_require_int_field`, and `_build_model_from_manifest(architecture)` to perform explicit, fallback-free manifest-driven architecture dispatch.
   - Preserved `MonsoonResCNN` instantiation and defaults for existing C3-A/C5-A manifests.
   - Added `MultiScaleBranchResCNN` dispatch requiring all 7 approved fields (`in_history_days=3`, `dynamic_channels=6`, `static_channels=2`, `hidden_channels=48`, `num_blocks=4`, `local_dilation=1`, `large_dilation=3`).
   - Rejected missing, empty, non-mapping, non-string, or unknown architectures with `ArtifactLoadError` before `torch.load`.
   - Made `model.load_state_dict(state_dict, strict=True)` explicit.

## Untracked C6-A Files Updated / Added During Remediation
2. `models/multiscale.py` (updated from Gate 1 implementation)
   - Updated `MultiScaleBranchResCNN.forward` to accept both 3D `[S, H, W]` (passed by `inference/rollout.py`) and 4D `[B, S, H, W]` `static_norm`, matching `MonsoonResCNN.forward`.
3. `tests/science/test_c6a_inference_dispatch.py` (new)
   - 21 public `load_engine` compatibility, unknown-architecture rejection, cross-architecture incompatibility, and SHA-256 tamper tests.
4. `tests/science/test_c6a_boundary.py` (new)
   - 11 dilation-3 edge, corner, 3-cell boundary-band, no-wraparound, and exact replicate-padding tests on `32x36`.
5. `scripts/science/benchmark_c6a_cpu.py` (new)
   - Reproducible alternating 10-step CPU rollout benchmark on `32x36` (`eval` + `torch.inference_mode`, `perf_counter_ns`, no `tracemalloc` during timing).
6. `reports/science/c6a_reproducible_cpu_benchmark.json` (new)
7. `reports/science/c6a_inference_dispatch_tests.json` (new)
8. `reports/science/c6a_boundary_tests.json` (new)
9. `reports/science/c6a_gate1_5_remediation_report.md` (new)
10. `reports/science/c6a_remediation_diff.md` (this file)

## Protected Files & Worktrees Confirmed Untouched
- `models/transition.py`, `serve.py`, `inference/rollout.py`, `inference/transforms.py`, `inference/validation.py`, `artifacts/manifest.json` — unmodified.
- `checkpoints/model.pt` (C3-A) — SHA-256 `502956977A1BCE67BE2C512B5886C8C907B439DD57F86CD0926345622A55DDE8` (unchanged).
- `checkpoints/candidates/c5/c5a_retry/model.pt` (C5-A) — SHA-256 `35D2A35C0B98F0C53D884546D975616CCC7C1F47929391A16D3B3684F48E51E9` (unchanged).
- `C:\Users\Vicky Patel\Desktop\1st Year\DevForge-h2` (`feat/vicky-h2-qualification`) — untouched.

