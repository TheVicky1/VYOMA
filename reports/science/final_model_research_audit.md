# Final model research audit and freeze

## Overall result: PASS WITH CONDITIONS

The independent evidence supports **RETAIN C3-A**. C6-A is completed and preserved as a non-promoted challenger. Remaining conditions are submission work only: retain validator evidence with the released artifact and create the mandatory two-page brief.

## Scientific verification

All three candidates use the same 718 succeeded 2018--2019 validation windows and split-date hash `86bb7cd13692cd582d520c2dfe461969ffd4df0d45f47ee60c1a3dbd2e5e0a0f`. C6-A V4-A evidence identifies `evaluation/benchmark.py@v4-a`; its V4-B report identifies `evaluation/shocks.py@v4-b` at kit commit `689c8798bbff7f318a1e74878a6985abc646080a`.

All 20 stored paired-bootstrap comparisons were checked: each has 718 windows, 14-day blocks, 2,000 replicates, seed `20261126`, a consistent `mean_a - mean_b`, and a mean within its recorded 95% interval.

C6-A improves forecast points (11.7890 vs 9.6354), Day-1 precipitation RMSE (-0.07151 mm/day, CI [-0.12065, -0.02719]), Day-10 t2m variance (+0.01184, CI [+0.00574, +0.01865]), and Arabian propagation (119/718 vs 55/718). Those are model-conditioned findings, not universal physical proof.

Promotion is correctly blocked by Bay warm-ocean behavior: passed-all declines from 703/718 to 617/718, stable cases from 714/718 to 686/718, and paired `max_z` rises +0.25976 (CI [+0.10363, +0.43423]). C6-A maximum Bay z is 10.993 versus C3-A 6.482. This violates the predeclared no-regression gate.

The saved shock evidence records 718/718 exact null identity and uses the `val` split only; it explicitly preserves the sealed 2020--2021 split. The diagnostic evidence reports active wide-context use without a detected dilation-lattice artifact, but this is not a certification of spatial realism.

## Artifact and production verification

| Artifact | SHA-256 | Result |
| --- | --- | --- |
| C3-A production | `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8` | unchanged / active |
| C5-A challenger | `35d2a35c0b98f0c53d884546d975616ccc7c1f47929391a16d3b3684f48e51e9` | unchanged |
| C6-A challenger | `f55569a2449dea97bc2cd360967e60b864aace83e7cad2fc82350afa4a918ba0` | unchanged / archived |

C6-A's isolated manifest names `MultiScaleBranchResCNN` and its matching checkpoint. Public `load_engine("artifacts/candidates/c6/c6a")` loaded it; finite deterministic 1-step and 10-step rollouts succeeded. The root manifest still names `MonsoonResCNN` and the C3-A hash, and root `serve.py` uses it by default unless mock mode is explicitly requested.

The official validator rehearsal passed all six checks against that same C3-A root artifact at the pinned official kit commit. It remains applicable to production C3-A, not to C6-A promotion. C6-A model-only 10-step CPU serving evidence is 102.4 ms mean and 1.24 MiB serialized output; production behavior was not changed.

## Formal freeze

Model experimentation is closed. Do not start C7, C5-B, another loss-weight run, or another architecture experiment. C3-A remains production; C5-A and C6-A remain preserved research candidates. Reopening training requires explicit authorization and a measurable complete-system failure.
