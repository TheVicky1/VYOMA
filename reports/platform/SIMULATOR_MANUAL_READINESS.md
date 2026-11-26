# Simulator end-to-end and manual readiness — 27 November 2026

## Live local services

Simulator frontend and product API: http://127.0.0.1:8080
Genuine official CPU engine: http://127.0.0.1:8000
The product uses the official server over bounded loopback HTTP; the marketing website is not used. Services were left running for the user's manual testing. Restart loses in-memory contexts; reload inputs after restart. No PR, commit, push or model promotion was performed.

Selected model: C3-A / MonsoonResCNN, checkpoint SHA-256 `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`, matching the scientific retain decision. No weights, transforms, training source or original scientific report files were changed.

## Final acceptance

Evidence folder: reports/platform/simulator-e2e-20261127. It contains the final consolidated summary, logs/JUnit, metadata/artifact manifest, official validator/scanner/helper records, fresh-export evidence, genuine browser captures, live numerical audit and its one-off script as a text artifact. An SHA-256 index records evidence contents.

- **207 pytest tests passed, 2 skipped, 22 warnings, 12 subtests passed.** Skips/warnings remain visible; no relaxation or invented checkpoint/training evidence.
- Genuine horizons 1/10/14, null equality, physical finiteness/ranges, input immutability and repeat-request isolation pass.
- Official validator passes all six list/base64 cases. Official scanner scores15/15 with zero flags; exact official shock-helper parity passes.
- Genuine separate-process product/official HTTP passes, including configured-origin preflight, explicit context continuity, Prime protection, export/import and unavailable-upstream errors.
- Fresh declared export runs genuine services with runtime module origins inside the export and without research candidate checkpoints.
- Real Chrome on temporary test services passes demo, custom/preset changes, revision updates, shared scales/units, actual fixture dates, JSON upload, preview, replay/imported rerun, invalid-upload recovery, recorded evidence, upstream loss clearing, no uncaught page errors and no external browser requests.
- A separate serial Chrome run against the actual manual port8080 passes without stopping the manual engine. Its upstream-fault-injection flag is false because that destructive test was intentionally omitted on the service left for the user; the isolated full acceptance run performs and passes it.
- Root lint and source whitespace checks pass. Required model artifact/source inventory remained unchanged during final consolidated acceptance and verifies afterward.

The consolidated release status stays partial: constrained Linux/Docker and final release/submission review are separate open gates. Passing local integration is not final hackathon qualification or proof of no vulnerabilities.

## Additional live numerical audit

Performed against the exact manual engine/product URLs, not development mocks:

1. Product Prime exactly equals direct official-engine output for1/10/14 days.
2. Bay warming, Arabian wind stall and arbitrary custom intervention output arrays exactly equal official `/simulate` output using each exported physical delta. No approximation/tolerance substitution was needed for forecast tensors.
3. Each compare tensor exactly equals float32 alternate-minus-Prime.
4. Independently recomputed full-grid rainfall from output precipitation with cosine-latitude weights matches backend daily and cumulative values to numerical precision.
5. Null intervention exactly equals Prime. Scenario capacity, stale revision rejection, invalid/boolean horizons, duplicate JSON rejection and exact replay pass.
6. Model identity matches root artifact, official metadata, adapter metadata and scientific evidence. The matching training record is exposed and its legacy-note discrepancy is disclosed.

Two manual audit clients initially overlapped and the browser test received the expected busy-admission response, causing its ready-state wait to time out. The numerical audit passed; a serial browser rerun then passed. The API correctly rejects overlapping mutations rather than queuing/duplicating inference. Do not run simultaneous audit mutations against the user's manual server and interpret the designed503 as a broken simulation.

For the bundled sample across the entire14-day grid, Prime ranges are:

| Variable | Observed range |
| --- | --- |
| Temperature | 271.2869–311.6696 K, approximately -1.86–38.52°C |
| Daily precipitation | 0–46.9394 mm/day |
| u10 | -3.3556–11.7947 m/s |
| v10 | -2.5829–8.9261 m/s |
| Pressure | 99,284.59–101,918.49 Pa, approximately992.85–1019.18 hPa |
| Column water vapour | 4.5103–71.5545 kg/m² |

These are observed model outputs for that fixture/horizon, not universal expected values, future truth or per-location accuracy guarantees. Changing inputs/phase/intervention legitimately changes them. Named Bay/Arabian interventions do not guarantee monotonic precipitation changes everywhere. Impact indicators are regional daily means, not flood depth or official warnings.

## Reporting correction found in this audit

The matching C3-A validation report contains an inherited producer limitation claiming an H1 horizon4 checkpoint. Its checkpoint-matched C3-A training log records a completed horizon10 curriculum. The original report/metrics remain untouched. The product report now supplies bounded, checkpoint-matched training context and an explicit source-note warning, shown in Scientific Observatory. Wrong-checkpoint/malformed training logs cannot supply another model's evidence. The matching log is included in the release inventory. Regression tests cover the mismatch and raw-report preservation.

## Generalization and overfitting assessment

This smoke test cannot establish absence of overfitting. The bundled demo is a training-partition sample, useful for integration and determinism, not independent forecast accuracy.

Recorded C3-A training log: last horizon10 epoch train loss0.265744 and validation loss0.280124, a relative gap of approximately5.41%. These are training-objective losses, not physical-unit RMSE; a modest gap is not proof of no overfitting or correct unseen weather. Validation was also used repeatedly to compare candidates, so it is not an untouched final test.

Matching saved evaluation records use718 validation windows in2018–2019, with training dates2005–2017 and sealed2020–2021 test dates. Split/normalization/leakage regression tests pass. The full external NetCDF is absent at the expected test path, so its raw-data audit remains skipped locally; no new held-out accuracy evaluation was fabricated or run on sealed data.

| Lead | Latitude-weighted t2m RMSE | Latitude-weighted rain RMSE |
| --- | --- | --- |
| Day1 | 0.8916 K | 4.5490 mm/day |
| Day4 | 1.6708 K | 6.1404 mm/day |
| Day8 | 1.9450 K | 6.4167 mm/day |
| Day10 | 2.0207 K | 6.4628 mm/day |

Day4 skill versus the better saved baseline is positive across all six channels. Day8 temperature/rain skill and several day10 skills are negative; longer-lead model error/limitations remain real. These are aggregate recorded validation metrics, not error bars for a new point forecast. Counterfactual sensitivity is not proven real-world causality.

## Manual test sequence

1. Open http://127.0.0.1:8080 and refresh if it was open before the product restart.
2. Choose a horizon (10 default,14 to compare with the ranges above), then Load Genuine Training Sample.
3. Inspect all six layers, forecast-day slider and cell inspector; temperature/pressure UI conversions should be°C/hPa.
4. Select Bay or Arabian preset and Apply & Simulate Alternate. Inspect all three maps and impact tables/curves.
5. Select Null Shock and Apply & Simulate Alternate. The difference should be zero. Rerun uses the saved scenario configuration; changing controls alone does not replace it.
6. Try a custom box/channel/delta, preview, then apply. Test independent alternate slots.
7. Export, import, then rerun the imported alternate. Review Scientific Observatory's actual metrics, limitations and training-note warning.
8. Invalid input should show a controlled error; reloading valid input should recover. Wait for an active operation to finish before starting another.

The servers are loopback-only, in-memory and not an authenticated public service. Constrained Linux, final source freeze, reviewed non-draft brief/attribution and final submission gates remain pending.
