# C5 Controlled Forecasting Experiment Report

## Final decision: D — Blocked

No C5 candidate was accepted or evaluated. C3-A remains active and unchanged.

## Audit

The checkout is `feat/vicky-science` at `666ccae2b202b20a65af20a99a56c509783b4609`. It advanced from the requested C5 starting commit via the committed Linux line-ending integrity fix. The active model hash remains `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`; static hash remains `fa31be…519031bd`; transform hash is the intentionally updated `85b557…41269af`, matching the current manifest.

C4 natural-analogue research was reviewed and was not used. The unchanged official evaluation protocol and sealed 2020–2021 split remain required.

## Selected experiment

C5-A is a single-factor test of whether C3-B's unsuccessful t2m emphasis was too large. It exactly retains C3-A's architecture, seed, AdamW setup, loss components, and 1→2→4→8→10 curriculum. The sole difference is normalized state-MSE channel weight for t2m: 1.00 → 1.10. It writes only to `checkpoints/candidates/c5/c5a_retry` and `artifacts/candidates/c5/c5a_retry`.

Hypothesis: a small t2m emphasis may improve Day-8/10 temperature skill without the broad regression observed with C3-B's 1.25 emphasis. Risk: C3-B already indicates that excessive emphasis can harm aggregate forecasting and rainfall balance.

## GPU execution result

GPU preflight passed: NVIDIA GeForce RTX 4060 Laptop GPU, PyTorch 2.14.1+cu126, CUDA available. The bounded run began deterministically and completed its h=1 stage (six epochs). Its latest h=1 validation loss was 0.1298.

The execution environment repeatedly terminated the detached GPU process after approximately 40 seconds, before h=2 and before the final checkpoint/artifact export. The training code only exports `model.pt` after all curriculum stages, so no candidate checkpoint, manifest, forecast benchmark, or shock benchmark exists. The partial `resume_stage1_h1.pt` is not a candidate and must not be evaluated or promoted.

No second experiment was launched: running another configuration under the same termination constraint would not produce usable evidence.

## Acceptance assessment

All C5 acceptance criteria are **not evaluated**, rather than failed:

- forecast points and mean skill: unavailable;
- lead/channel RMSE, TP CSI, and variance ratios: unavailable;
- year/season generalization: unavailable;
- physical, null-shock, locality, Bay, and Arabian checks: unavailable.

No conclusion about the C5-A hypothesis can be drawn from stage-1 loss alone.

## Required next action

Run the existing isolated command in a persistent local terminal or CI runner that permits the approximately 9-minute full GPU job:

```powershell
..\monsoon-gpu-venv\Scripts\python.exe scripts\science\train_c5.py --config configs\ml\c5a_retry.yaml
```

Only after it exports a checkpoint should the unchanged validation and shock evaluation scripts run. C3-A must remain active unless the completed candidate clears every predeclared safeguard.

