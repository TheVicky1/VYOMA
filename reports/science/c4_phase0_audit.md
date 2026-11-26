# C4 Phase 0 — Repository and Scientific Audit

**Audit date:** 2026-11-26  
**Repository:** `feat/vicky-science` at `0959d60cb67729072559ab53ff4e898cf5d4f795`  
**Scope:** read-only audit; no model, artifact, checkpoint, training, or evaluation source was changed.

## C3-A provenance

| Item | Verified value |
| --- | --- |
| active checkpoint | `checkpoints/model.pt` |
| checkpoint SHA-256 | `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8` |
| static SHA-256 | `fa31be8cea8b8dd3a6fa4ce7a680ce75efbee5b57c23c1375ef285cc519031bd` |
| transforms SHA-256 | `32b4b6fd5c09d96639e00ede1ea9537f6caf8da2b4cb6f7eca70602fb4d3fe68` |
| architecture | 3 history days, 6 dynamic + 2 static + 2 phase channels, 48 hidden channels, 4 residual blocks |
| horizon / partitions | 1–14 days; 2005–17 / 2018–19 / sealed 2020–21 |

The root manifest agrees with `artifacts/candidates/c3/c3a/manifest.json`. C1, C2, C3-A, and C3-B remain separate. Existing untracked resume checkpoints were not touched.

## Implementation audit

`MonsoonResCNN` flattens normalized three-day history and concatenates static fields plus source-day sine/cosine phase. It predicts a normalized residual added to the final input state. It has no periodic-boundary assumption.

The inference engine verifies artifact hashes, copies caller buffers, applies a delta exactly once to the final frame, rolls autoregressively, advances phase, and inverse-transforms into physical units. Training is fully free-running: predictions rather than truth become later inputs, so gradients propagate across the requested horizon. The current loss is normalized state MSE + log-rain L1 + spatial-gradient L1 + optional rain-variance matching. It has no paired-counterfactual objective or prescribed propagation target.

The V4 evaluator uses pinned official helpers. The V4-B runner pairs prime, Bay, Arabian, and null trajectories, retains exact null equality, and does not alter official shock masks or thresholds. V4-D/V4-D.1 add lead/channel, wind, regime, and reachable-versus-far energy analysis.

## Evidence and discrepancies

- Root C3-A hashes match the handoff and manifests.
- Historical V4-D/V4-D.1 evidence was produced at `1384b49…`; this checkout is `0959d60…`. It is usable historical evidence, but C4 diagnostics must record the current code hash when regenerated.
- C3-A reports 718/718 physical-valid and zero-shock equality, 55/718 Arabian propagation, 707/718 Bay propagation, and 9.6354 forecast points.
- `pytest tests/science -q`: 45 passed. Full platform collection is blocked in the local CPU environment by a missing `fastapi` package.

## Diagnosis and recommendation

Arabian failures are not dominated by instability, invalid output, or teleportation: C3-A is localized, non-teleporting, and physically valid in all 718 validation windows. The dominant bottleneck is the late outward-energy criterion. A large Day-1 local wind response decays while most energy remains near the intervention mask; the late outside-near energy usually does not exceed 2% of peak total energy. JJAS/SW-monsoon/high-wind regimes account for most passes, while NE-winter response is nearly absent. The 718 daily windows overlap substantially and are not independent samples.

Do not add persistence or spatial-spreading losses. Retain C3-A. First refresh the diagnosis on the current revision; a later C4 candidate requires a defensible observational supervision target, not an objective derived from the official score.

