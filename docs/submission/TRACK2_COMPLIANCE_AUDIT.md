# Track 2 submission audit — 27 November 2026

## Decision

The production engine satisfies the tested API, bundled-artifact and offline CPU requirements. The previously missing successful constrained Linux rehearsal has now passed. A standalone, exactly two-page submission PDF has been prepared as `docs/submission/Monsoon_Twin_Brief.pdf` and visually inspected.

This is **execution compliance**, not a guarantee of a top-10 finish or hidden qualification. Recorded forecast and shock diagnostics expose material scientific weaknesses below. The remaining external action is to submit the public repository and the PDF before the organizer's hard cutoff. The user confirmed that a PDF is required; the exact cutoff date/timezone and portal receipt have not been independently verified.

Final follow-up: the full acceptance suite and canonical-Dockerfile Linux rehearsal also passed on clean commit `cee273b22ab13a7a5741176fe2684cef87ff0544`, including the new README/logo commits. The final brief and README use that run's more conservative 10-day maximum 0.388225 s and peak 979,566,592 bytes (934.2 MiB). Its records are `final_linux_summary.json` and `final_local_acceptance_summary.json`; full final evidence is retained at `/tmp/monsoon-judge-linux-cee273b` and `/tmp/monsoon-guidelines-final-cee273b`. Final document/evidence refreshes do not change engine, HTTP or frontend implementation.

Initial tested baseline: clean commit `7fa0a07e004860dbafbe8cac36443d36fd09d2bc`. Active checkpoint SHA-256: `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`. Subsequent changes in this audit concern presentation labels, documentation and brief generation; no weights, architecture, training, serving contract or forecast values were changed. Browser checks were repeated after the label corrections. Evidence and its exact source identity must be retained; a later commit is not silently represented as the tested clean baseline.

Authority: the supplied organizer summary and [the official R1 contract](https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/main/docs/R1_CONTRACT.md). Exact runtime tooling is pinned by digest in `scripts/platform/official_sources.json`.

## Mandatory submission and execution requirements

| Requirement | Result | Evidence and limits |
|---|---|---|
| Public repository | PASS | GitHub repository metadata reports `TheVicky1/DevForge` visibility `public`. |
| Root `serve.py`; exact command `python serve.py --port 8000` | PASS | Genuine default engine, host `0.0.0.0`, CPU selected. Constrained container launched this exact command. No dashboard or landing-page server is required for automated scoring. |
| `POST /health` readiness | PASS | Official validator passed. Linux readiness 6.371 s, below the contract's 120 s startup window. Warmup happens before readiness, not as an undisclosed scored-call download. |
| `POST /simulate` canonical JSON | PASS | Nested physical arrays in/out; input 3 x 6 x 32 x 36; perturbation null or 6 x 32 x 36; output steps x 6 x 32 x 36. Genuine official validator and independent HTTP tests passed. |
| Coordinates, channels and units | PASS | South-to-north 6.5–37.5 N; west-to-east 65.5–100.5 E. Order t2m K, tp mm/day, u10/v10 m/s, msl Pa, tcwv kg/m2. Seasonal phase belongs to the last input day; the first output is the following day. |
| Perturbation semantics | PASS | Physical delta is applied once to the final observed input before normalisation and recursive prediction; baseline input is preserved. Zero perturbation is deterministic. |
| Weights and static inputs inside repo | PASS | Tracked ordinary-Git `checkpoints/model.pt` (726,425 bytes), `artifacts/static.npz` (7,999 bytes), `artifacts/transforms.json` (686 bytes), manifest and inference source. Actual bytes and hashes verified; no LFS pointers. |
| Nothing downloads during scoring | PASS for required runtime | Serving closure uses local files and provided CPU libraries. Real run completed under `--network none`. Networked dependency/image preparation is separate from runtime. Optional marketing pages still request Google Fonts; they are not an engine dependency or required by the automated judge. The actual simulator browser check made no external requests. |
| No GPU | PASS | CPU-only PyTorch image, engine `device='cpu'`, no GPU/device requests in Docker configuration. |
| Four CPUs | PASS | Cgroup quota `400000 100000` = 4 CPUs. Four Torch threads configured. |
| 6 GB memory | PASS | Docker cap requested as 6,000,000,000 bytes; cgroup effective cap 5,999,996,928 bytes. Peak 979,566,592 bytes (934.2 MiB); no OOM; container exited 0. |
| Each scored request below 5 seconds | PASS on measured requests | Eleven 10-day Linux HTTP requests: p50 0.339980 s; p95 0.373719 s; max 0.388225 s. One-day 0.090204 s; 14-day 0.357769 s. Timings include HTTP encode/decode/validation, not just a model forward pass. Unknown hidden inputs/hardware are not measured. |
| Responses below 80 MB; no redirects | PASS | Ten-day body about 1,228,286 bytes; 14-day about 1,719,413 bytes. Redirect and trailing-slash behaviour checked by HTTP tests. |
| Offline sandbox / read-only repo | PASS | Linux amd64 on Apple Silicon emulation; network none, non-root UID 10001, read-only rootfs and repo, writable temporary evidence path. Write-denial and network probes passed. Exact host is disclosed; this is not native judge-hardware certification. |
| Exactly two-page brief PDF | PREPARED | `Monsoon_Twin_Brief.pdf`, two pages verified by pypdf and visually rendered. Uses matching reports, real UI capture and measured Linux evidence; no draft watermark or invented hidden scores. The user must upload the PDF to the required submission destination. |
| Deadline 10 AM; later pushes do not count | EXTERNAL ACTION | Treat as a hard freeze. Push/merge any intended submission changes and upload the PDF before the organizer's cutoff. A local file, local commit, running server or open PR is not a portal submission confirmation. No portal receipt is claimed. |

## Fresh checks performed

The complete acceptance run is retained outside the checkout at `/tmp/monsoon-guidelines-audit`:

- Dependency check, environment snapshot, lint and complete tests: passed. Actual pytest console summary: **213 passed, 2 skipped, 12 subtests passed**, with 22 warnings. JUnit counts include the subtests; they must not be misreported as 225 distinct top-level tests.
- Genuine CPU engine: physical validity, 1/10/14 horizons, deterministic null, artifact identity and immutability: passed.
- Standalone official HTTP and separate product HTTP: passed.
- Fresh exported-source bundle: passed without relying on the original working tree.
- Unchanged official kit at commit `689c8798bbff7f318a1e74878a6985abc646080a`: source digests verified, validator passed, scoring-helper parity passed.
- Official repository scanner: **15/15, no flags** (8 anti-cheat, 7 code-health points). This is the scanner's observed result, not a promise of judges' manual award.
- Browser acceptance with the real model: passed, including map selection and independently recomputed regional rainfall, zoom/pan/reset, scientific units, preset/custom inference, null equality, replay, uploads, error recovery and mobile navigation. No browser errors or external requests.
- Post-label-change browser acceptance also passed at `/tmp/monsoon-guidelines-label-check`.

Constrained Linux evidence is retained at `/tmp/monsoon-judge-linux-7fa0a07`. Selected machine-readable records are committed under `reports/platform/track2-guidelines-20261127/`. Full Docker inspect, image identity, logs and original manifests remain in the external evidence directory, with hashes in `evidence_index.json`.

The image dependency layer was prepared online. The original Dockerfile's GitHub-fetch step was initially slow; a temporary equivalent Dockerfile copied the already digest-verified, unchanged official kit through a named build context instead. Those organizer tools were prepared before the network-disabled run. No model, weather input or serving dependency was fetched at runtime, and no serving source was replaced by the image. The original build subsequently completed successfully; the clean-commit final rehearsal used that canonical image rather than the prepared-context alternative.

The consolidated runner reports `local_acceptance_passed=true`, `final_release_accepted=false`. Its remaining science/submission review flags are internal accountable-review records, not additional organizer-specified API requirements. This audit does not invent attestations merely to turn that internal flag green. A successful Linux run now exists even though the earlier consolidated run had no externally supplied review record.

A supplementary **eight-call** sequence also passed under the same offline Linux CPU/RAM constraints: five repeated baselines on the one genuine bundled training sample, Bay warming, Arabian wind stall and null. This is explicitly **not five distinct hidden real windows**. All eight outputs were physically valid and under 5 s; slowest response 0.341106 s. Repeated/null outputs matched exactly; both shocks responded and were localised. Bay propagation passed; Arabian propagation failed the official causality diagnostic on this sample as well. See `official_shock_probe.json`. An initial probe-wrapper attempt supplied the wrong box type to the diagnostic helper; it was corrected to the official box constants and the complete sequence was rerun. The failed wrapper record remains in external evidence, not represented as a serving failure or hidden qualification.

## Forecast quality — 45 points: implemented, with material score risk

Checkpoint-matched `reports/science/c3a_val_benchmark.json` records 718 validation windows, all successful, on 2018–2019. The stored day-4 skill versus persistence is positive for every channel. Against the **better** of persistence and climatology, day-4 skills are:

| Channel | Day-4 RMSE | Skill vs better baseline |
|---|---:|---:|
| Temperature | 1.670820 K | +2.2851% |
| Rainfall | 6.140359 mm/day | +3.4391% |
| Eastward wind | 1.420685 m/s | +11.2255% |
| Northward wind | 1.321851 m/s | +8.0163% |
| Pressure | 255.807956 Pa | +8.1551% |
| Column moisture | 5.439615 kg/m2 | +11.2344% |

Heavy-rain CSI at 10 mm/day is 0.521432 / 0.344733 / 0.307292 at days 1 / 4 / 8. At day 8 the better climatology baseline's CSI is 0.307444, marginally higher than the model. Day-8 skill vs the better baseline is negative for temperature (-13.2324%), rainfall (-0.8905%) and column moisture (-0.1013%).

The report's organizer-formula diagnostic is **9.635414 / 45** (9.493234 RMSE points plus 0.142180 CSI points). This is a recorded validation diagnostic, **not a hidden score or a prediction of the final score**. It is nevertheless a serious warning against assuming that API compliance or a polished dashboard implies a winning forecast model.

Five new hidden real windows cannot be evaluated in advance. The audit did not open the sealed 2020–2021 test partition, access hidden dates, rerun the full validation dataset or retrain. Chronological split logic and matching provenance were inspected, but this does not independently prove absence of overfitting or all training-data leakage. Vicky should prioritize precipitation CSI and extended-lead skill if pursuing a new candidate, while protecting the frozen submission and evaluating on validation only.

## Dynamics — 25 points: actual response, with weak propagation tails

Matching `c3a_shock_benchmark.json` records:

| Check, out of 718 | Bay warming | Arabian wind stall |
|---|---:|---:|
| Nonzero response | 718 | 718 |
| Localised day-1 response | 718 | 718 |
| Outward propagation | 707 | 55 |
| Within 5-standard-deviation stability bound | 714 | 701 |
| Physically valid | 718 | 718 |
| All shock checks | 703 | 55 |

Null equivalence is exact in 718/718 windows (maximum difference 0). The Bay response is usually localised and propagating. The Arabian propagation rate is only 7.66%; the model is not consistently satisfying that criterion. Maximum standardised responses reach 6.48 (Bay) and 22.63 (Arabian) in the validation tails, above the 5-std dynamics condition, despite physically valid output.

Mean day-8 spatial-variance ratios are within 0.4–2.5 across all six channels, and the stored mean-ratio anti-blur diagnostic is 10/10. That is not an all-window pass: rainfall lies in the target interval in only **41.92%** of individual validation windows. Avoid presenting average anti-blur points as universal structure preservation.

The stored mean causality diagnostic is 13.185063/15; it coexists with the above failed checks because scoring gives partial credit. Do not sum these diagnostics with scanner and brief points to advertise a predicted total or top-10 guarantee.

Supplementary 14-day use-case evidence is exploratory: 72 strided windows out of **714** available 14-day validation windows, not all 718 ten-day windows. `docs/science/USE_CASE_LIMITATIONS.md` still says 718 for that denominator; the JSON correctly says 714. The older `c3a_val_benchmark.json` H1/horizon-4 limitation text also conflicts with the matched C3 training context; the product evidence endpoint already discloses the mismatch. These source-report wording issues should be reconciled by Vicky without rewriting measured results. The submission brief avoids repeating the stale claims.

## Honest code / product claims — 15 points

The checkpoint is a real local PyTorch state dictionary, loaded with `weights_only=True` after checksum validation. The default path never selects the explicit development mock. The serving closure has no external weather service, secret token or runtime download. Predicted tensors are real network output, not dashboard animations, preset lookup tables or precomputed hidden responses. Synthetic warmup is internal and not labelled as observations.

The full tracked tree inspected here contains 601 files and about 174.9 MiB of content. Required inference artifacts are tiny relative to the 6 GB cap; the larger marketing images are not loaded by `serve.py`. Existing MIT license and third-party notices are present. Source and scan review are not a legal certification of every upstream dataset or asset right.

This audit corrected sector labels introduced by the latest UI work:

- Predicted rainfall is no longer labelled as measured or simulated dam inflow. No dam-release recommendation is implied.
- The soil-water bucket is labelled illustrative, with its fixed assumptions and heuristic check disclosed; it is not observed root-zone water or validated sowing advice.
- The full-domain >100 mm panel refers to forecast-period accumulation and includes ocean cells; it is not a local flood-depth model.
- Wind summaries describe 10 m surface winds and counts of low-wind days; they do not imply turbine power or MWh production.

An all-zero-rainfall edge case was also corrected: the domain panel now reports no positive-rainfall location instead of inventing a hotspot at 0 N, 0 E. Its cell-count badge describes the active scenario rather than silently falling back to baseline counts. A browser regression checks the dry-domain result.

No engine/science ownership files were modified to conceal failures or manufacture performance.

## Brief — 15 points

The earlier PDF was exactly two pages but marked DRAFT, used an older UI capture and described uncompleted release gates. A separate `Monsoon_Twin_Brief.pdf` now explains:

1. Learned transition, physical tensor contract, recursive rollout and local artifacts.
2. Chronological split provenance, six-channel RMSE/skill and heavy-rain CSI.
3. Shock success/failure counts, null consistency and anti-blur limitations.
4. Actual constrained Linux latency/memory, reproducible startup and official checks.
5. Real manual-demo flow and honest spatial/domain limits, with citations and attribution.

It is generated by `scripts/platform/build_submission_brief.py` from checkpoint-matched reports and successful acceptance evidence. The builder rejects incompatible reports, unmatched local acceptance, unsuccessful supplied Linux evidence and a PDF exceeding two pages. Both pages were rendered and inspected for readable tables, complete text, no overlap or clipping. A separate PDF is available for the portal; its existence does not mean it has been uploaded or accepted.

## Required before the cutoff

1. Review the PDF and the disclosed scientific limitations with Vicky. Do not claim perfect shock dynamics, no overfitting, guaranteed physical realism, guaranteed hidden values, or a top-10 result.
2. Ensure any intended audit/presentation changes are committed and merged through the protected-main workflow before the cutoff. No direct push to main; do not assume an unmerged branch will be scored.
3. Confirm the public repository URL and the precise organizer deadline date/timezone. Upload the standalone PDF in the actual submission channel and retain the receipt.
4. Freeze and record the submitted repository commit and PDF SHA-256. Avoid a last-minute checkpoint swap without repeating contract, artifact, physical-output, runtime and report-matching checks.
5. For desk review, start root server at :8000 and the simulator adapter at :8080. The separate optional landing server is :3000. The submission API is not the marketing site or the dashboard's `/api` adapter.

The remaining scientific weaknesses cannot be repaired by relabelling, UI work, clipping output, changing metric definitions, excluding failed windows, or consuming sealed/hidden data. Any new model must earn improvement through a genuinely measured validation comparison.
