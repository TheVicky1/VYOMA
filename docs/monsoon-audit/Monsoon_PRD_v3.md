# Multiverse of Monsoon Product Requirements and Implementation Specification

Track 2 implementation specification version 3 and acceptance checklist | 26 November 2026

Use this document to build the product from scratch, prioritize implementation, and collect evidence of readiness. A competitive submission needs a compliant offline simulator, measured forecast skill, credible shock behavior, and a live dashboard with one defensible impact extension.

This is an internal engineering specification, not the two page submission brief. P0 means eligibility, interface, qualification, or essential product readiness. P1 means competitive improvement. P2 means optional work after P0 and measured model quality. Mandatory denotes a stated organizer rule; Derived denotes an engineering consequence; Recommendation denotes our proposed design. No feature guarantees a win.

## 1 Start with eligibility and project provenance

### G01 Build original work during the hackathon

Build the product from scratch during the event and keep evidence of how it was developed.

Classification: P0 | Mandatory

Requirement: The supplied rules require the repository, training, weights and dashboard to be built during the hackathon. Open source libraries are permitted. Create the repository during the event and keep the core implementation and training history reproducible.

Acceptance checks: Record component authorship, library licenses, dated commits, training configuration and checkpoint creation. Confirm the submitted implementation and weights were produced during the permitted period.

Evidence to collect: Dated commits, dependency attribution, training logs and checkpoint manifest.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### G02 Establish the authoritative kit

The full official contract decides small details that can break an otherwise good project.

Classification: P0 | Derived

Requirement: Pin OfficialAbhinavSingh/yug-monsoon-kit commit 689c8798bbff7f318a1e74878a6985abc646080a and release v1.0.0. Review docs/R1_CONTRACT.md plus all monsoon_r1 modules. Download and hash release assets. Keep organizer tooling unchanged in development tooling, separated from inference imports.

Acceptance checks: Read the entire contract and validator before implementing the server. Compare every requirement in this document against them. Log conflicts rather than silently guessing.

Evidence to collect: Contract copy, release manifest, file hashes and contract decision log.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

Do not apply other tracks’ rules to Track 2. In particular, the DOOM one GB cap, Track 3 LLM ban and Track 4 AI prohibition do not transfer. Track 2 does not explicitly require a Dockerfile or a demo video in the supplied text.

## 2 Judging and submission obligations

| Criterion | Points | Required evidence |
| --- | --- | --- |
| Forecast error | 30 | Per variable and lead results at days 1 4 8 |
| Heavy rain hits | 15 | Hits misses and false alarms |
| No blur | 10 | Spatial variability and structure diagnostics |
| Shock behavior and stability | 15 | Paired intervention tests |
| Repository check | 15 | Offline artifacts real training no lookup tricks |
| Brief | 15 | Maximum two page PDF |

Qualification requires valid outputs on all eight hidden requests, beating repeat yesterday at day four, and sensible reaction to at least one shock. Five weather windows are from 2023–24: monsoon onset, heavy rain, heatwave, cyclone and winter disturbance. Three shock tests involve warm Bay of Bengal, weaker Arabian Sea wind and zero shock. Forecast scoring compares against the better of persistence and climatology. Exact public scoring functions and thresholds are specified in sections 15 onward. The hidden evaluation orchestrator and hidden windows are not published.

The top ten qualifying teams proceed to desk review. Reviewers apply a new shock, inspect the impact extension and ask technical questions. The top two advance to finals. The supplied Track 2 text gives no numerical rubric or fixed presentation duration for the human stages.

### G03 Package the complete submission

Judges must be able to run the project without downloading missing pieces.

Classification: P0 | Mandatory

Requirement: Public repository created during the hackathon; training code; root serve.py; local model weights under the stated two GB limit; separate dashboard code; training and running README; maximum two page PDF. Interpret size conservatively and confirm whether two GB covers weights or the entire bundle.

Acceptance checks: Fresh clone includes real checkpoint bytes rather than unresolved LFS pointers. All runtime assets are present. Record final commit before deadline; later changes are ignored.

Evidence to collect: Release manifest, clean machine run transcript, final commit and brief.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### G04 Document design and failure modes

The brief must explain why the engine works and where it fails.

Classification: P0 | Mandatory

Requirement: Page one covers model design, prevention of drift and blur, and failure modes. Page two covers visualization and impact use case. Include USP, architecture and technical approach without exceeding two pages.

Acceptance checks: Every claimed metric has a matching experiment; screenshots show live model output; no invented accuracy or unsupported causal claims.

Evidence to collect: Final PDF and links from claims to experiment artifacts.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

## 3 Data contract and processing

| Index | Variable | Physical unit |
| --- | --- | --- |
| 0 | t2m | K |
| 1 | tp | mm/day |
| 2 | u10 | m/s eastward |
| 3 | v10 | m/s northward |
| 4 | msl | Pa |
| 5 | tcwv | kg/m² |

### D01 Audit the provided data

Check what the file actually contains before changing it.

Classification: P0 | Derived

Requirement: Inspect NetCDF dimensions, time coverage, coordinates, units, fill values, static fields, masks, temporal continuity and statistics. Expected daily years are 2005–2021 inclusive on a 32 by 36 grid, expected 6209 consecutive dates. The NetCDF builder exports data(time,channel,lat,lon) and static(static_channel,lat,lon). Do not assume ERA5 source units override delivered units.

Acceptance checks: Verify all six fields align. Identify missing days and duplicates. Confirm whether tp is already daily mm accumulation. Do not sum or multiply by 1000 without metadata evidence.

Evidence to collect: Dataset audit report and metadata dump.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### D02 Preserve grid and channel alignment

Every value must refer to the correct place and weather variable.

Classification: P0 | Derived

Requirement: Canonical dynamic tensor is time by 6 by 32 by 36; static fields are aligned land_sea_mask and orography_m. Preserve actual latitude orientation and longitude conventions.

Acceptance checks: Use a synthetic cell marker and channel sentinels through loading, transforms, API and rendering. Verify north south direction and coastlines. No silent spatial transpose.

Evidence to collect: Alignment tests and coordinate map.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### D03 Use leakage free chronological splits

Test on later years so the result reflects genuinely unseen weather.

Classification: P0 | Recommendation

Requirement: Suggested split: 2005–2017 training, 2018–2019 validation, 2020–2021 internal test. Split before constructing sequences. Entire histories and targets remain within their partition. Never use hidden 2023–24 weather for training or tuning.

Acceptance checks: Check every sample timestamp and no crossing of partition boundaries. Fit extra scalers, thresholds and imputation only on training data. Random overlapping window splits are unacceptable evidence.

Evidence to collect: Split manifest and automated timestamp assertions.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### D04 Create consecutive daily windows

The model learns from three days and predicts the days immediately after them.

Classification: P0 | Derived

Requirement: For last observed day t use t−2 t−1 t as input and t+1 onward as targets. Do not bridge missing dates. Use actual dates for training season labels, never as a lookup key in inference.

Acceptance checks: Inspect first and last examples; verify target offset, all channels, leap periods and year transitions.

Evidence to collect: Window builder code and sample index manifest.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### D05 Keep transformations reversible

The model can use scaled numbers inside, but the API must speak real units.

Classification: P0 | Mandatory physical units and recommended transforms

Requirement: Use supplied stats.json according to its actual schema. Candidate extras: train derived standardization and log1p rain. Persist channel names, statistics, transform version and inverse transforms. Perturb in physical space before nonlinear transforms.

Acceptance checks: Round trip ordinary and extreme values within a documented numerical tolerance. A one K perturbation remains one K. Reject accidental Celsius or hPa API outputs.

Evidence to collect: Transform tests and versioned metadata.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### D06 Handle missingness explicitly

Missing data must not quietly turn into zero rain or zero temperature.

Classification: P0 | Derived

Requirement: Audit NaNs, masks and fill values. Use justified imputation or masked losses only if necessary. Do not let future targets inform input repair. Require finite API inputs as stated by the wire contract; return a clear client error for malformed input.

Acceptance checks: No unexplained NaNs or fill sentinels reach training. Document excluded windows and their counts.

Evidence to collect: Missingness report and processing log.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### D07 Condition on geography and season

Terrain, coastlines and time of year help explain different weather patterns.

Classification: P0 | Mandatory inputs and derived handling

Requirement: Bundle the two official static channels. Add coordinate encodings if useful. Use doy_sincos for the last input day and advance phase each generated day. Use [sin(2*pi*doy/365), cos(2*pi*doy/365)] exactly, including in leap years. For inference advance the supplied phase by 2*pi/365 per day; do not infer a year. The separate calendar day climatology uses 366 slots and must not be confused with phase encoding. No calendar year is available at inference.

Acceptance checks: Check day advancement near year end. Static fields align with dynamics. Train and inference seasonal encoding agree.

Evidence to collect: Static artifact hashes, phase tests and conditioning ablation.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### D08 Balance rare and ordinary weather

Heavy rain needs attention without making the model predict storms everywhere.

Classification: P1 | Recommendation

Requirement: Moderately oversample training extremes and transitions while retaining ordinary seasonal coverage. Define event sampling thresholds on training data. Preserve ocean cells.

Acceptance checks: Compare hit rates, false alarms and ordinary weather error before and after resampling.

Evidence to collect: Sampling configuration and regime metrics.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

## 4 Forecast engine requirements

### M01 Build a genuine learned transition model

The engine must calculate tomorrow from the supplied weather, rather than replay stored forecasts.

Classification: P0 | Mandatory

Requirement: Use learned parameters trained during the permitted event. Three daily states and geography season feed a joint six variable transition. Persistence is a benchmark, not the final placeholder.

Acceptance checks: Different input histories produce meaningful outputs; inspect training losses and checkpoint loading. No date recognition, archived trajectories or hidden request identifiers.

Evidence to collect: Training source, logs, weights and input sensitivity tests.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### M02 Perform free running rollouts

After predicting tomorrow, the model must use that prediction to continue.

Classification: P0 | Derived

Requirement: Maintain a sliding three day window and feed generated states back. Return next day through requested horizon, not input history. Support integer horizons 1 through 14 as the product contract; MAX_STEPS=14 is published, although the starter itself does not enforce it. The grader scores ten steps.

Acceptance checks: Trace a short rollout and verify each input. Compare one step and recursive errors. No future ground truth enters inference.

Evidence to collect: Rollout trace and tests.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### M03 Train for compounding error

A model that is good for one day can still fail after several days.

Classification: P1 | Recommendation

Requirement: Start with one day training then compare free running curricula such as 1 2 4 8 10 steps. Use multi step losses. Scheduled sampling is optional and must earn its complexity.

Acceptance checks: Evaluate fully recursive predictions at leads 1 4 8 and 10. Choose checkpoint using held out metrics and stability, not one day training loss.

Evidence to collect: Training curriculum and lead wise results.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### M04 Treat rainfall separately where useful

Rain is mostly low or zero but occasional large values matter greatly.

Classification: P1 | Recommendation

Requirement: Compare nonnegative rain heads, log transformed losses, physical space rain error and optional occurrence amount heads. Keep joint atmospheric features for coupling.

Acceptance checks: No negative rain. Measure extremes and false alarms, not only average error. Verify inverse transforms on large values.

Evidence to collect: Rain loss ablation and event contingency tables.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### M05 Prevent collapse into smooth averages

Forecast maps should retain meaningful weather patterns as days pass.

Classification: P0 | Mandatory objective with recommended implementation

Requirement: Measure spatial variance, gradients, spectra or structure functions against truth by lead. Add modest structure losses only when useful. Preserve local pathways and avoid excessive downsampling.

Acceptance checks: No synthetic noise added for apparent sharpness. Detail improvements must accompany truth based skill or event improvements.

Evidence to collect: Lead wise structure diagnostics and image comparisons.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### M06 Keep trajectories physically bounded

Forecasts must stay numerical and sensible throughout the rollout.

Classification: P0 | Mandatory stability with derived safeguards

Requirement: Finite outputs; precipitation nonnegative; column water nonnegative as a sensible constraint. Monitor channel ranges and tendencies. Use justified output parameterization rather than silent NaN replacement.

Acceptance checks: Ten day tests across held out regimes and shocks pass. Stress test 15 and 30 days as stability only, without claiming that horizon has forecast skill. Log constraint activation.

Evidence to collect: Stability suite and range diagnostics.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### M07 Model cross variable relationships

An intervention should be able to influence more than the edited layer.

Classification: P1 | Recommendation

Requirement: Use shared representations or explicitly coupled components. Examine wind moisture rainfall and pressure responses. Six independent per cell regressions are weak unless evidence proves adequate dynamics.

Acceptance checks: Cross channel sensitivity is nonzero where plausible, bounded and context dependent. Do not enforce a predetermined rainfall sign for every warm shock.

Evidence to collect: Sensitivity plots and ablation.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### M08 Use an architecture suited to CPU limits

A smaller model with stronger evidence is preferable to an impressive model that misses the deadline.

Classification: P1 | Recommendation

Requirement: Start with compact residual CNN and optional small multiscale branch; benchmark lightweight operator variants only if time permits. Compare local support and global context. Use appropriate regional boundary padding, never unjustified east west periodic wrapping.

Acceptance checks: Measure complete request latency, memory, forecast skill and shock locality for each candidate. Training may use GPU unless organizers add a restriction; inference may not.

Evidence to collect: Architecture comparison and CPU profile.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### M09 Make physics claims defensible

Physics aware means specific justified constraints, not a claim to solve the entire atmosphere.

Classification: P1 | Recommendation

Requirement: Do not claim exact water mass or energy conservation from six fields. Evaporation and vertically integrated moisture flux are missing. msl is not terrain surface pressure; t2m over ocean is not SST. Any proxy budget must state assumptions.

Acceptance checks: Technical review can trace each physical claim to inputs, equations and tests.

Evidence to collect: Physics assumptions register.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

## 5 Intervention and multiverse requirements

### S01 Apply the initial intervention correctly

Change the last observed day once, then let the same model evolve both worlds.

Classification: P0 | Mandatory

Requirement: Accept null or physical delta tensor 6 by 32 by 36. Copy history and add delta only to init_states last day before transformation. Do not modify earlier days or reapply shock at each forecast step.

Acceptance checks: Unit test exact changed cells and values before normalization; verify original input remains unchanged. Warm ocean changes t2m by +3 K and tcwv by +15 percent of last state in the specified Bay box. Monsoon stall multiplies both wind components by 0.6 in its box.

Evidence to collect: Perturbation semantics tests.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### S02 Guarantee zero shock equivalence

Doing nothing must produce exactly the same weather forecast.

Classification: P0 | Mandatory

Requirement: Null and all zero perturbation follow equivalent deterministic computation. Model evaluation mode and isolated request state prevent stochastic differences.

Acceptance checks: Compare every returned value for null and zero tensor over repeated requests and request order permutations. Prefer exact equality; public null_consistent accepts maximum absolute branch difference divided by channel std at most 0.001. Contract prose says below 0.001; target zero to satisfy both.

Evidence to collect: Zero shock regression output.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### S03 Accept arbitrary valid shocks

Judges must be able to try a new location or magnitude without new code.

Classification: P0 | Mandatory live test implication

Requirement: No preset detection or hardcoded outputs. Support all channels according to contract. Dashboard convenience presets create ordinary physical tensors.

Acceptance checks: Try unseen rectangles or smooth patches, multiple channels, positive negative and zero values. Confirm API supports sparse non preset tensors.

Evidence to collect: General intervention tests.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### S04 Measure initial locality and evolving propagation

A local change should not instantly redraw all of India or disappear without influence.

Classification: P0 | Mandatory objective

Requirement: Compare paired branch trajectories. Measure normalized per channel difference energy inside and outside shock support and geographic spread over time. Avoid spatially global input normalization that instantly couples all cells unintentionally.

Acceptance checks: Tests cover announced types and new regions. Look for directional propagation, stable amplitudes and response beyond initial support over time. Do not fabricate circular ripples or impose arbitrary monotonic spread.

Evidence to collect: Difference maps and lead wise response curves.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### S05 Test sensitivity and out of distribution shocks

Larger or unusual changes should not secretly break the simulator.

Classification: P1 | Recommendation

Requirement: Sweep physically reasonable amplitudes and both signs; distinguish tested range from arbitrary user input. Maintain valid tensor handling consistent with the contract. Do not silently clamp valid organizer shocks unless authorized.

Acceptance checks: No discontinuous preset behavior, shared state leakage or invalid outputs. Surface untested magnitude cautions in UI without changing official API semantics.

Evidence to collect: Amplitude sweep and tested domain statement.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### S06 Describe counterfactual limits honestly

The alternate world is what this model predicts, not proof of what nature would do.

Classification: P1 | Recommendation

Requirement: Label outputs as model conditioned intervention responses. Avoid causal certainty. Artificial shocks lack observed alternate truth; do not invent supervised alternate targets. Input noise robustness must not train the network to ignore all changes.

Acceptance checks: Claims and charts distinguish forecast verification from sensitivity diagnostics.

Evidence to collect: Scientific limitations and training rationale.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

## 6 API reliability and deployment

### A01 Match the official HTTP contract

The grader talks directly to your server and expects an exact format.

Classification: P0 | Mandatory

Requirement: Root command python serve.py --port 8000; listen 0.0.0.0. POST /health returns status ready and model_name after loading. POST /simulate accepts init_states, doy_sincos, steps, perturbation and returns rollout plus inference_ms. Plain nested JSON lists and physical units.

Acceptance checks: Run official validator. Verify types, keys, dimensions and lead indexing. Canonical output is nested lists; also accept the kit base64 input form so the published validator passes. Enforce response below 80 MiB and no redirects. Do not change POST health to GET only or return normalized arrays.

Evidence to collect: Validator transcript and request fixtures.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### A02 Start offline and load once

The model should be ready before it announces readiness.

Classification: P0 | Mandatory

Requirement: Load weights, transforms and static arrays once. Warm up without network access. Grader waits up to 120 seconds for health. Resolve paths robustly and require no runtime installation.

Acceptance checks: Cold launch on clean environment without caches or internet succeeds within budget. Health does not falsely announce readiness.

Evidence to collect: Cold start timings and artifact list.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### A03 Meet the complete request deadline

The five second limit includes turning predictions into a response.

Classification: P0 | Mandatory

Requirement: Each ten step answer returns under five seconds on four CPU cores with six GB RAM and no GPU. Profile parsing, transforms, model loops and serialization. Ten steps contain 69120 output scalars. Use inference mode, appropriate thread counts and no GPU calls.

Acceptance checks: Benchmark repeated uncached requests and worst tested regimes on comparable hardware. Report p50 p95 maximum and RSS with hardware details. Target margin below deadline; local timing is not a guarantee of grader timing.

Evidence to collect: Benchmark script and machine specification.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### A04 Run from a read only repository

Evaluation must not fail because a library tries to write next to the code.

Classification: P0 | Mandatory

Requirement: Write only to /tmp; configure caches and temporary paths accordingly. No checkpoints, downloads or generated files in repo at runtime. All extra dependencies must be bundled. Available packages include CPU torch numpy scipy pandas xarray sklearn lightgbm onnxruntime fastapi flask uvicorn.

Acceptance checks: Launch with repository permissions read only and network blocked. Verify import and execution, cache locations and no runtime dependency downloads.

Evidence to collect: Offline sandbox rehearsal.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### A05 Isolate requests and validate inputs

One simulation must not change the next user’s simulation.

Classification: P1 | Derived

Requirement: No shared mutable history or hidden recurrent carryover. Disable dropout for deterministic official path. Validate contract shapes and finite values. Reject malformed requests cleanly without weakening valid contract support.

Acceptance checks: Repeat A B A requests and parallel calls; A results agree. Malformed JSON produces an understandable client error and server survives. Exact error status policy follows contract.

Evidence to collect: Isolation and error tests.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### A06 Report timing and failures honestly

A successful looking response must not conceal a broken model.

Classification: P1 | Derived

Requirement: Use monotonic timing and report parsing through output preparation, matching the starter pattern. The field excludes final framework serialization and transfer, so report full HTTP timing separately; the client deadline is authoritative. Never fabricate runtime, replace NaNs silently or substitute persistence while claiming model success. Fail during startup for missing or mismatched artifacts.

Acceptance checks: Corrupt checkpoint and absent static field tests fail clearly. Metrics distinguish model compute and total HTTP time.

Evidence to collect: Failure injection tests.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

## 7 Dashboard feature requirements

### U01 Drive the dashboard from the real simulator

Every displayed forecast must come from your own live engine.

Classification: P0 | Mandatory

Requirement: Separate dashboard code from server code. Prime and alternate views call own /simulate with visible request provenance. No prerecorded branch output passed off as live.

Acceptance checks: Judge chooses a new shock; network trace and request log show a fresh call and displayed response. A backend failure is shown instead of stale success.

Evidence to collect: End to end demo and request identifiers.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### U02 Compare both worlds at the same time

Users should immediately see what changed and on which day.

Classification: P1 | Recommendation

Requirement: Prime alternate and difference views share coordinates, variable and day slider. Use same absolute color range for paired maps and zero centred diverging difference scale. Include baseline input view separately from forecast day one.

Acceptance checks: Check synchronized leads, units, legends, signs and exact cell values. No independent autoscaling that exaggerates branch differences.

Evidence to collect: Dashboard walkthrough.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### U03 Provide a usable intervention editor

Users should choose a region and say how much to change it in ordinary units.

Classification: P1 | Recommendation

Requirement: Draw or select region; select channel; set physical amplitude; preview support and extrema; reset. Wind weakening percentage converts vector components into physical deltas. Smooth edge option is useful but must display actual applied tensor.

Acceptance checks: Outside selected support stays zero; changing sign and resetting work; negative coordinate orientation does not invert selection. Arbitrary valid region reaches backend.

Evidence to collect: Editor unit tests and sample requests.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### U04 Expose all six weather layers

Show the atmospheric story rather than rain alone.

Classification: P1 | Recommendation

Requirement: All channels, wind vectors or clearly labelled components, map cell tooltip and regional timeline. UI may display Celsius hPa while API remains K Pa. Use legible rain legend and distinguish missing values from zero.

Acceptance checks: Cross check tooltip values against JSON and conversion equations. Label daily accumulation rather than instantaneous rainfall intensity.

Evidence to collect: Unit conversion and UI checks.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### U05 Work completely offline

The interface must remain usable without map tiles or scripts from the internet.

Classification: P0 | Derived offline readiness

Requirement: Bundle basemap boundaries, scripts, icons, fonts if used and build output. No CDN or remote tile requirement. Show loading, errors, timeout, current model version and latency.

Acceptance checks: Disconnect network and clear browser caches before demo. Confirm no stale output after failed run.

Evidence to collect: Offline UI rehearsal.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### U06 Respect the actual spatial resolution

A coarse grid should not pretend to predict weather street by street.

Classification: P1 | Recommendation

Requirement: Show grid resolution and coordinate support. Region aggregation uses cell intersections or disclosed centre inclusion and area weights when appropriate. Do not imply finer resolution by interpolation.

Acceptance checks: Small selected region warns if below supported scale. Ocean and land inclusion are explicit. Map smoothing does not change scientific data.

Evidence to collect: Aggregation method and tooltip review.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### U07 Export reproducible scenarios

Another person should be able to rerun the exact experiment.

Classification: P1 | Recommendation

Requirement: Export initial state provenance, phase, horizon, physical delta, model hash, transform version and raw outputs. Include display conversions separately. Keep judge inputs out of hardcoded runtime fixtures.

Acceptance checks: Export then replay yields same deterministic result. No hidden UI only intervention state.

Evidence to collect: Replay test and manifest schema.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### U08 Add uncertainty only with evidence

Spread across runs can show uncertainty, but it is not automatically a probability.

Classification: P2 | Recommendation

Requirement: Optional small ensemble with paired members for prime and branch. Separate model spread from scenario differences. Verify coverage or calibration before probability language. Keep official inference budget intact.

Acceptance checks: No random decorative bands. Quantify runtime and reliability; ensemble mean does not erase heavy rain structure without disclosure.

Evidence to collect: Calibration plots or explicit uncalibrated spread label.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

## 8 Impact extension requirements

### I01 Deliver one complete rainfall impact workflow

Show what the simulated rainfall change means for a selected region.

Classification: P0 | Mandatory extension with recommended scope

Requirement: Recommended extension is Monsoon Rainfall Stress Explorer. Compute daily and accumulated rain, branch difference, low rain days, heavy rain days and temperature exposure from live output. Disclose thresholds and aggregation. Use strict rain >10 mm/day for the benchmark event layer; keep any user defined impact threshold distinctly labelled. At least one scientific or social impact extension is required; this particular choice is optional.

Acceptance checks: Change a shock and verify every impact number recomputes from returned fields. Trace cumulative mm as sum of daily mm/day over one day increments. Distinguish thresholds chosen by user from official warnings.

Evidence to collect: Impact formulas, live integration test and assumptions.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### I02 Keep impact claims within available data

Useful indicators do not need exaggerated promises.

Classification: P1 | Recommendation

Requirement: Do not claim verified crop yield loss, flood depth, population affected, reservoir inflow or official heatwave classification without necessary compatible data and validation. Total column water is not near surface relative humidity. Daily t2m may not be daily maximum; verify metadata.

Acceptance checks: Every metric lists inputs, formula, unit, threshold source, limitations and missing determinants.

Evidence to collect: Impact metric register.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### I03 Use optional soil water proxies transparently

A simple water bucket can illustrate stress if its assumptions are visible.

Classification: P2 | Recommendation

Requirement: Optional storage update clips prior storage plus rain minus evapotranspiration and drainage between zero and capacity. Soil capacity, initial moisture and losses are assumptions unless sourced. Do not equate proxy stress to agronomic diagnosis.

Acceptance checks: Mass accounting and unit tests pass. Compare prime and branch under identical assumptions; conduct parameter sensitivity.

Evidence to collect: Proxy equations, assumption panel and sensitivity plots.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

## 9 Evaluation evidence and audit workflow

### V01 Build a trustworthy local benchmark

Prove model improvements with later unseen years, not attractive screenshots.

Classification: P0 | Derived

Requirement: Evaluate persistence, training derived seasonal climatology and learned candidates on identical held out windows. Report normalized and physical error per variable and leads 1 4 8; heavy rain contingency tables and spatial metrics; stability and latency. Use official formulas if released.

Acceptance checks: Do not label proxy local scores official scores. Record seasons, sample counts and model selection decisions. Include failure cases, not only best examples.

Evidence to collect: Machine readable metrics, evaluation code and representative plots.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### V02 Keep evidence for architectural additions

Every extra component should have a reason to exist.

Classification: P1 | Recommendation

Requirement: Ablate rollout training, rainfall treatment, static geography, season conditioning and anti blur losses on fixed split and comparable budget. Retain additions when benefit exceeds cost.

Acceptance checks: Report regressions as well as improvements. New checkpoint requires rerunning core regression suite.

Evidence to collect: Ablation matrix and checkpoint manifest.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

Build and review procedure: Create the new repository during the hackathon. Track implementation against the feature IDs and maintain a component inventory as the product develops. Mark every feature Not checked, Pass, Partial, Fail or Not applicable; add owner, evidence and fix. A screenshot alone cannot pass a backend requirement. Unknown is not Pass. Resolve P0 failures first, then train and evaluate P1 improvements. Re run the complete P0 suite after the final checkpoint and final packaging.

Suggested inventory: server entrypoint; datasets and provenance; models and creation dates; checkpoints; preprocessing; forecast loop; shock semantics; dashboard data sources; impact formulas; external calls; caches; dependency locks; deployment requirements; training logs; tests; licenses. Record exact paths and commits for each.

## 10 Implementation patterns to avoid

| Implementation pattern | Required response |
| --- | --- |
| Online weather APIs or remote model downloads | Remove from inference; bundle permissible artifacts |
| Stored trajectories selected by date or scenario | Remove lookup path; compute from provided state |
| Only one day forecast or teacher forced demo | Implement true recursive rollout |
| Shock re applied each day | Apply once to final observed state |
| SST claim from t2m | Relabel as near surface air temperature |
| Negative rain or silent NaN replacement | Fix output parameterization and training |
| Artificial expanding shock rings | Replace with actual branch difference |
| Dashboard fixture masquerading as live model | Wire real endpoint and expose failures |
| GPU only inference | Build and benchmark CPU path |
| CDN tiles scripts or fonts required | Bundle offline assets |
| Street level precision from coarse fields | Disclose resolution and aggregate honestly |
| Unverified crop flood or probability claims | Reduce to supported indicators or validate properly |
| Climatology as final weather engine | Use learned dynamics; one year climatology is allowed by scanner |
| Heavy smoothing or random sharpening | Measure real structure and rain skill |

## 11 Questions that must be closed before final submission

Open organizer decisions are limited to details not published in the kit: hidden climatology construction and window aggregation, exact hard gate aggregation across channels, inference container Python and package versions, deadline and timezone, treatment of any extra training data or pretrained core models, exact weight size interpretation, and hosted endpoint instructions if organizers depart from default offline evaluation. Do not block core implementation on these; use provided data, newly trained weights, deterministic output and default offline launch.

The contract mixes optional public endpoint instructions with the default organizer run offline path. Implement the offline path first. The localhost schema validator explicitly allows private addresses. If a hosted submission is requested separately, its public URL must be accessible without redirects or sleeping for the stated 48 hour period. A validator pass is not a forecast or causality score.

## 12 Delivery sequence and final go no go

Sequence: eligibility and kit audit → contract compliant minimal learned server → chronological baseline benchmark → day four skill → rollout and rain improvements → shock tests → CPU and offline packaging → live dashboard → single impact extension → ablations and final rehearsal → brief and frozen submission.

Go only when all mandatory and qualification checks have evidence: eligible work; complete offline artifacts; official validator pass; all test requests valid; day four persistence improvement; sensible shock response; zero shock equivalence; stable ten day output; request deadline; read only execution; dashboard live coupling; impact extension; two page brief; public final repository and deadline commit. Local success cannot guarantee hidden benchmark qualification.

Live demo script: show three day input and model version; run Prime; let reviewer choose new region and magnitude; preview intervention; run branch; compare day one four eight maps; inspect wind moisture rainfall evolution; show regional accumulated rain impact; open measured validation and limitations. Prepare honest answers about blur, drift, rare rain, boundary inflow, intervention validity and CPU tradeoffs.

## 13 Research and source register

Primary requirements source: user supplied Yugaantar DevForge Tracks overview and complete Track 2 text. Requirement wording and scoring above derive from that text. Repository and contract sources were reviewed at commit 689c8798bbff7f318a1e74878a6985abc646080a, release v1.0.0. Exact requirements below reference public modules; hidden orchestration remains unavailable. Research below supplies design ideas, not organizer rules or evidence of performance on this dataset.

GraphCast autoregressive forecasting — https://arxiv.org/abs/2212.12794

FourCastNet neural operators — https://arxiv.org/abs/2202.11214

FuXi long lead forecasting — https://doi.org/10.1038/s41612-023-00512-1

NeuralGCM physical and learned components — https://www.nature.com/articles/s41586-024-07744-y

Physical limitations of ML weather models — https://doi.org/10.1029/2023gl107377

MAUSAM South Asian monsoon assessment — https://doi.org/10.1029/2025MS005568

Perturbation response in AI weather models — https://doi.org/10.1029/2025JH001180

## 14 Audit index

Use feature IDs in issues and pull requests. A component can pass one feature while failing another. Preserve evidence against the exact submitted commit and checkpoint.

| ID | Feature | Priority |
| --- | --- | --- |
| G01 | Build original work during the hackathon | P0 |
| G02 | Establish the authoritative kit | P0 |
| G03 | Package the complete submission | P0 |
| G04 | Document design and failure modes | P0 |
| D01 | Audit the provided data | P0 |
| D02 | Preserve grid and channel alignment | P0 |
| D03 | Use leakage free chronological splits | P0 |
| D04 | Create consecutive daily windows | P0 |
| D05 | Keep transformations reversible | P0 |
| D06 | Handle missingness explicitly | P0 |
| D07 | Condition on geography and season | P0 |
| D08 | Balance rare and ordinary weather | P1 |
| M01 | Build a genuine learned transition model | P0 |
| M02 | Perform free running rollouts | P0 |
| M03 | Train for compounding error | P1 |
| M04 | Treat rainfall separately where useful | P1 |
| M05 | Prevent collapse into smooth averages | P0 |
| M06 | Keep trajectories physically bounded | P0 |
| M07 | Model cross variable relationships | P1 |
| M08 | Use an architecture suited to CPU limits | P1 |
| M09 | Make physics claims defensible | P1 |
| S01 | Apply the initial intervention correctly | P0 |
| S02 | Guarantee zero shock equivalence | P0 |
| S03 | Accept arbitrary valid shocks | P0 |
| S04 | Measure initial locality and evolving propagation | P0 |
| S05 | Test sensitivity and out of distribution shocks | P1 |
| S06 | Describe counterfactual limits honestly | P1 |
| A01 | Match the official HTTP contract | P0 |
| A02 | Start offline and load once | P0 |
| A03 | Meet the complete request deadline | P0 |
| A04 | Run from a read only repository | P0 |
| A05 | Isolate requests and validate inputs | P1 |
| A06 | Report timing and failures honestly | P1 |
| U01 | Drive the dashboard from the real simulator | P0 |
| U02 | Compare both worlds at the same time | P1 |
| U03 | Provide a usable intervention editor | P1 |
| U04 | Expose all six weather layers | P1 |
| U05 | Work completely offline | P0 |
| U06 | Respect the actual spatial resolution | P1 |
| U07 | Export reproducible scenarios | P1 |
| U08 | Add uncertainty only with evidence | P2 |
| I01 | Deliver one complete rainfall impact workflow | P0 |
| I02 | Keep impact claims within available data | P1 |
| I03 | Use optional soil water proxies transparently | P2 |
| V01 | Build a trustworthy local benchmark | P0 |
| V02 | Keep evidence for architectural additions | P1 |

## 15 Authoritative source map and interpretation rules

This specification supersedes the earlier audit document. Mandatory requirements come from the supplied PS and R1_CONTRACT.md. Public implementation details come from contract.py, client.py, scoring.py, schema_validator.py, repo_scan.py, stats.py, build_dataset.py and template/serve.py. Product choices are recommendations unless explicitly classified mandatory. Do not interpret weak static checks as permission to violate the PS. Where code and prose differ, implement the stricter compatible behavior and record the difference.

| Source | Implementation consequence |
| --- | --- |
| R1_CONTRACT.md | Physical API grid units shocks validity hosting and score requirements |
| contract.py | Exact coordinates channel order MAX_STEPS phase helpers and decoder |
| client.py | HTTP status redirect body size and wall time behavior |
| scoring.py | Exact metrics thresholds score mapping and shock response tests |
| schema_validator.py | Six requests across list and base64 input formats; no forecast score |
| repo_scan.py | Inference import closure archive heuristics and 15 point split |
| build_dataset.py | Actual aggregation regridding variable schema and source difference |
| stats.py | Mean std and 366 day smoothed climatology |
| template/serve.py | API plumbing only; persistence is not a baseline checkpoint |
| NOTICE and LICENSE | ERA5 attribution and MIT notices |
| pyproject.toml | Kit Python >=3.10; numpy >=1.26 requests; optional serving and data dependencies |

Default build decisions: deterministic PyTorch CPU inference; FastAPI server; frontend built into offline static assets; local residual convolution model as first candidate; provided dataset only; no pretrained core; horizons 1–14; canonical list responses; list and base64 input compatibility; rainfall stress extension. These are implementation decisions, not claims that organizers prescribe this stack.

## 16 Exact grid temporal and data semantics

Grid centres are lat[i]=6.5+i for i=0..31, lon[j]=65.5+j for j=0..35. Array rows increase south to north. Grid cell edges are 6..38 N and 65..101 E at one degree spacing. A north up image usually needs reversed display rows or explicit coordinates; never reverse model arrays by accident. Coordinates describe coarse cell means, not point station observations.

Every non rain field is the daily average of 00 06 12 18 UTC samples, not an hourly 24 sample mean and not a daily maximum. Rain is daily 24 hour accumulation in mm/day. Three history days are oldest first. rollout[0] is the next UTC daily field after history[-1]. Do not shift targets to include the observed last day.

Training source reconstruction: WeatherBench2 data are initially time lon lat. Builder transposes to time lat lon. For rain it sums six hour accumulations ending 06 12 18 and next 00 UTC and converts metres to mm once. Non rain uses 00 06 12 18. The four surrounding integer grid means are averaged to half degree centres. Use the delivered dataset directly; do not repeat regridding or conversion.

Hidden dates after 2023-01-10 require ARCO because the referenced WeatherBench2 archive stops then. ARCO path reverses descending latitude, aggregates quarter degree data to integer centred one degree means using separable [.5,1,1,1,.5]/4 weights, then averages four surrounding integer centres. It sums hourly rain ending hours 1 through 24 and converts metres once; other fields use the same four daily times. This is a source pipeline difference to acknowledge, not a reason to download hidden years.

Static mask is fractional 0..1 after averaging; preserve it as float rather than assuming binary coast cells. Orography is surface geopotential divided by 9.80665 to metres. Both are exported inside static with labels land_sea_mask and orography_m. Extract only these small fields for inference. Do not ship the full daily archive.

Phase recurrence for current sin s and cos c with angle increment a=2*pi/365: next_s=s*cos(a)+c*sin(a), next_c=c*cos(a)-s*sin(a). Save old s and c before updating both. Define whether transition t to t+1 consumes source phase or target phase and use that convention consistently during training and inference. Recommended transition input is source phase, advanced after producing the next state. API phase is fixed to last observed day.

Calendar caveat: kit doy_sincos uses an integer ordinal over a fixed 365 denominator; leap year day 366 therefore has the same phase as day 1. Year is not recoverable from phase. Do not add a Gregorian calendar reconstruction dependency. Climatology uses month day mapped to leap reference year 2000, a different indexing scheme; for phase conditioned learned anomalies either train a phase based seasonal representation or document interpolation ambiguities. Keep dated climatology in evaluation tooling where actual dates exist.

## 17 Release assets and data acquisition gates

Release v1.0.0 contains API_CONTRACT.md, india_climate_train.nc, stats.json, monsoon_r1_kit-1.0.0-py3-none-any.whl and SHA256SUMS.txt. The data asset is 122831709 bytes; stats is 355 bytes. Release metadata was reviewed. Binary dataset contents and release statistics must be verified after download before training; a metadata digest is not proof that a local file was inspected.

| Asset | Published SHA256 |
| --- | --- |
| india_climate_train.nc | f37bdbd0bd44e6fe951adf36c9a08620075f9d17de391b04c97d61f06797903b |
| stats.json | f00103a38a93dcbaea4e4bd31da3db6862812cd2807bd2224c51264054e014a7 |
| API_CONTRACT.md | e49e70c065d3b709ade37718ae2466a8e4845daaa4603b7d6793b209a3db5513 |
| kit wheel | 23c983b8be2715af9b472be1a74a137820e91f3e9bd21755af450ada25000672 |

Acquisition gate: download outside the final submission tree; verify SHA256SUMS; open NetCDF using available compatible backend; assert variable dimensions, channel labels, coordinate arrays, expected dates, finite values and physical ranges; check stats channels mean std length six and positive finite std. Compare data derived stats to supplied stats within recorded tolerances. Fail with a useful message on mismatch rather than silently permuting channels.

Expected raw dynamic float32 size is about 164.8 MiB for 6209 days; actual loading and training memory include extra copies and gradients. Avoid expanding the complete dataset into JSON. Use lazy or memory efficient batches. Keep raw data in a separate data root supplied through training configuration, with no import from serving.

## 18 Exact forecast metrics and points

Latitude weight w_i=cos(latitude_i) divided by its mean. rmse_lat computes per channel sqrt(mean over samples of mean over grid of squared error times latitude weight)). For no leading sample axes this reduces to ordinary latitude weighted spatial RMSE. Call the public function rather than implementing a subtly different average of RMSEs. All six channels and the whole supplied grid participate; do not mask out ocean in the benchmark metric.

Per channel skill is 1 − RMSE_model/min(RMSE_persistence,RMSE_climatology). Persistence repeats the final input state at each future lead. Zero reference error produces undefined skill, not perfect skill. Keep physical errors and normalized losses distinct. The public helpers do not specify the hidden orchestrator’s complete per window aggregation; report raw per lead per channel outputs and any aggregate convention explicitly.

Heavy event classification uses tp >10.0 mm/day, strictly greater, not >=10. CSI=hits/(hits+misses+false alarms). If no events exist in either map CSI is NaN, not automatically one. CSI reference is max(CSI_persistence,CSI_climatology). CSI skill=(CSI_model−reference)/(1−reference), undefined if model or reference is nonfinite or reference>=1.

forecast_points averages finite supplied window skill values and computes RMSE points=30*clip(mean_skill/0.12,0,1); CSI points=15*clip(mean_CSI_skill/0.10,0,1). Thus 12 percent mean relative RMSE skill and 0.10 CSI skill reach the respective public caps under the helper’s inputs. These are scoring saturation levels, not guaranteed achievable targets. Negative aggregate skill yields zero points. Invalid windows must be represented as failed windows as required by contract; do not omit them to inflate an average. Hidden outer orchestration is not included in the repository.

Day four qualification is stated as beating persistence; the public repository does not publish exact channel or window gate aggregation. Internal conservative target: positive aggregate day four skill and inspect every variable and regime, with no severe failures hidden by averaging. Do not claim a guaranteed qualification from a proxy.

## 19 Exact anti blur and validity behavior

Hard validity: output shape steps by 6 by 32 by 36; every scalar finite; rain never negative; temperature between 233.15 and 333.15 K inclusive. The public helper tolerates rain down to −1e−6 but the PS says never negative, so implement rain>=0. tcwv>=0 is an additional product constraint, not a published hard gate. Never silently repair NaNs to appear valid.

variance_ratio computes ordinary unweighted spatial population variance over all 1152 cells independently per channel. Day eight ratios are passed as windows by six. anti_blur_points averages finite ratios across windows per channel, then channel credit is clip(mean_ratio/0.4,0,1) if mean_ratio<=2.5, otherwise zero; nonfinite channels get zero. Ten points times mean channel credit is the score. A low ratio can receive partial credit, but inflation above 2.5 gets none for that channel. Report individual windows too; averaged compliance can hide failures.

Do not optimize anti blur by injecting noise or rescaling every field indiscriminately. A noisy map can preserve variance while worsening forecasts and the scientific claim. Match meaningful storm position, rain occurrence and coherent gradients using held out truth.

## 20 Exact shocks and response scoring

Official shock masks select inclusive centre coordinates in each box. Bay box lat 8..20 lon 82..94 selects indices rows 2..13 and cols 17..28, 144 cells. Arabian box lat 8..20 lon 65..75 selects rows 2..13 and cols 0..9, 120 cells. Do not add a land sea mask to these definitions; the rectangular definition is authoritative even if a selected cell is coastal or land.

warm_ocean physical delta: channel 0 gets +3.0 K; channel 5 gets 0.15*unperturbed final input tcwv; other channels zero. monsoon_stall delta: channel 2 gets −0.4*final u10 and channel 3 gets −0.4*final v10; other channels zero. It reduces vector magnitude to 60 percent without changing direction, including for negative components. Null is a zero tensor. The std argument to make_shock is not used to set these magnitudes.

Let delta_k=branch_k−prime_k; z=abs(delta/std); response energy E_kij=sum over channels (delta/std)^2. Use actual supplied channel std when available. STD_DEFAULT=[8,8,3.5,2.5,450,20] is a fallback in scoring.py, not verified release statistics and not a recommended replacement for them.

Nonzero check: max z>=0.001 anywhere in the rollout. Stable check: max z<=5.0 anywhere. These refer to branch difference, not deviation of absolute weather from its climatological mean. Do not clip absolute weather to five standard deviations and call it the shock criterion.

Near region is box_mask expanded three times by four connected neighbor dilation. This is Manhattan grid dilation, not a Euclidean three cell circle. Day one localization passes when day one total energy>0 and at least 0.60 lies in near. Compute on predicted day one, not the edited initial state.

Propagation: out_k is energy outside near. For ten steps late=mean(out[3:8]), meaning days 4 through 8 inclusive. It must satisfy BOTH late>1.5*out_0+1e−12 and late>0.02*max_k(total_energy_k, with numerical denominator protection). A persistent local response with no outward energy growth fails propagation even if stable. A globally smeared response can fail localization.

No teleport: Euclidean cell distance to any original box cell defines reachable radius 3+8*(k+1) for zero based forecast index k. For every step compute far energy fraction outside that radius using denominator max(total_energy,1e−12). The maximum fraction must be strictly below 0.05. This is an energy threshold in cell coordinates, not a strict zero influence or kilometre speed condition.

Each of two shocks is worth 7.5 points, divided into four quarters for nonzero, localization, propagation and stability. No nonzero response gives zero. Nonzero without localization earns only one quarter. Stability and propagation credit require localization. Both shocks passing all checks earn 15. Null inconsistency multiplies total causality score by 0.5. null_consistent accepts max(abs(a−b)/std)<=0.001 with matching shapes and finite values. Product target remains exact deterministic equality.

Model design implication: prefer controlled local interactions with enough receptive field growth over rollout. Global normalization or attention may introduce immediate distant response; pure per cell prediction may never spread. Neither architecture is banned, but measure these exact tests on multiple unseen windows. Do not append an artificial diffusion animation or scoring specific delta after inference.

## 21 Repository scanner requirements and limitations

The scanner allocates anti cheat 8 and code health 7. Anti cheat points=max(0,8−8 if any critical flag−2*warning_count). Any critical flag removes all eight anti cheat points. Warnings also go to human review. Static heuristics do not fully determine eligibility, security or originality.

Inference files are Python files whose text matches the simulate route pattern plus local modules imported transitively. External weather source names or URLs in these files trigger critical flags, including references in comments. Legitimate data download training utilities may contain such sources but must not be imported by inference. Avoid convenience __init__ modules that import training or evaluation tools. Keep source attribution in documentation and notices. Do not obscure imports or rename prohibited functionality to evade inspection.

Hardcoded date detection: at least three date literals in an inference file triggers a flag; five or more is critical, fewer is warning. Certain date/datetime/Timestamp construction patterns also warn. Serving should be date independent anyway. Avoid dated examples inside inference source; keep fixtures in testing code that does not serve routes or get imported at runtime.

Archive detection finds npy/npz arrays with first dimension>400 and final dimensions 32,36. Climate extensions nc nc4 grib grib2 zarr trigger warnings wherever shipped. A one year climatology is explicitly allowed by the scanner and stats.py builds a 366 by 6 by 32 by 36 seasonal artifact. This corrects the earlier uncertainty about all climatology tables being prohibited: seasonal statistics are different from daily multi year archives. They must not be used to replay real dated weather or bypass learned dynamics. Do not change array layouts to conceal archives.

Checkpoint heuristic recognizes certain extensions above 1024 bytes or a Hugging Face link, but the actual contract requires local usable weights. An npz static file or online link passing the heuristic does not satisfy checkpoint requirements. Run a real model load and inference in clean offline testing.

Code health points: training pipeline 3; server separate from UI 2; frontend present 1; README 0.5; checkpoint 0.5. Training detection looks for recognizable fit or gradient optimization code outside inference closure. UI plotting imports inside inference can remove separation credit. Keep frontend and plotting dependencies outside server imports. The scanner inspects a bounded frontend candidate set; verify the actual final tree. Do not add dummy markers to earn points.

Final scan must run against the exact submission directory with all artifacts included. Save JSON results, investigate each flag, and target a genuine 15/15 without manipulating the scanner. The kit source imports weather sources in data tooling; do not vendor the whole kit into serving imports. Development evaluation can use the kit in a separate environment.

## 22 Detailed API implementation contract for the coding agent

POST /health has no required body. Return HTTP 200 and status ready plus nonempty model_name only after artifact verification, model load and CPU warmup. Before readiness return a nonready status with HTTP 503 or let startup complete before opening the socket. Missing artifacts must stop startup. Readiness polling is every two seconds for up to 120 seconds.

POST /simulate requires init_states shape [3,6,32,36], doy_sincos length two ordered sine cosine, integer steps 1..14, perturbation null or [6,32,36]. Reject bool steps, ragged tensors, wrong shapes, nonfinite values, invalid base64 and oversized decoded shapes as HTTP 422 with stable error detail. Missing perturbation may be treated as null as a convenience; valid official requests must work unchanged. Request hardening is a product choice, not a published error status requirement. Do not require dates, authentication, preset names, static arrays or external URLs.

Accept list arrays canonically and the tolerated dict form b64 plus shape. Base64 is contiguous little endian float32; validate byte length equals product(shape)*4 and expected shape before allocating. Bound dimensions and total decoded elements as contract.decode_array does. Never unpickle user input. Return list arrays always; encode final output as float32 list values after finiteness checks. Include finite nonnegative inference_ms as JSON number. Valid response is HTTP 200 without redirect; errors must never be wrapped as a successful rollout.

The shared client always decodes ten steps because S_STEPS is SCORE_STEPS, even if a different payload were supplied. Therefore use official validator only for ten step checks; write direct HTTP tests for 1 and 14 steps. This client limitation does not mean the product should return ten steps for every request.

Client accepts response up to 80*1024*1024 bytes and rejects redirects and non200 status. Its wall timer covers request and response transfer, not the self reported inference_ms; JSON decoding occurs afterward in client.py. Implement comfortably below the deadline rather than exploiting this detail. Avoid streaming tricks, compressed custom formats or redirects to trailing slash endpoints.

Public hosted URL safety rejects private loopback link local reserved multicast and unspecified DNS addresses unless allow_private is explicitly true. schema_validator uses allow_private=True for local testing. Default organizer offline execution requires no public URL. A Docker network none container cannot be reached through ordinary published network ports; for robust rehearsal run validator inside the same isolated container or use an organizer compatible local bridge harness while separately disabling egress. Do not blindly treat the illustrative Docker command as a complete test setup.

## 23 Internal architecture and module boundaries

Required module responsibilities: serve.py contains CLI and HTTP app only; inference/engine.py owns load and rollout; inference/transforms.py contains pure reversible tensor transforms; models/transition.py defines learned network; data/prepare.py loads and audits training data; training/train.py owns optimization; evaluation/benchmark.py owns dated targets climatology and official metric calls; dashboard contains client and offline UI; impacts/rainfall.py computes pure live output indicators. Inference must never import training, data download or plotting modules.

Engine interface: load_engine(artifact_dir,device=cpu) validates manifest and creates immutable inference resources. engine.rollout(history_physical,phase,steps,delta_physical=None) returns float32 physical array of requested shape, with no shared per request history. Model internal step receives standardized history and static features plus phase and predicts the next state. Decoder and validation are independent of dashboard.

Artifact manifest must include schema version, model name, architecture configuration, channel order and units, coordinate arrays or grid hash, temporal context=3, transform versions, checkpoint SHA256, static SHA256, training split identifiers and seed. Do not include hardcoded evaluation dates in serving metadata consumed as model logic. Fail if artifact channel order or architecture differs.

Rainfall impact computation takes rollout plus optional region mask and declared thresholds; outputs daily regional mean mm/day, accumulation mm, event days, grid fraction above event threshold and branch differences. Use cosine latitude times intersected cell fraction for area weighting where available. This is separate from unweighted CSI and variance metrics. Do not compare an area sum of rainfall mm to a regional mean.

Recommended UI serving is a separate offline frontend process or a simple static file mount without plotting imports. Keep API paths unchanged. Prefer same origin or a local development proxy to avoid CORS; if enabling CORS, explicitly list local dashboard origins. No API key or login gate on official endpoints. Remote deployment accounts, databases and user management are outside core scope.

## 24 Build stages and executable acceptance cases

| Stage | Deliverable | Gate |
| --- | --- | --- |
| B0 | Pinned sources release manifests and data audit | Verified coordinates units fields hashes dates |
| B1 | Real minimal learned model and API | Offline ten step validator passes both formats |
| B2 | Baseline evaluation and rollout curriculum | Measured day four skill and no invalid states |
| B3 | Rain and structure improvement | CSI variance and errors recorded at leads 1 4 8 |
| B4 | Intervention engine | Official causality checks on both shocks and exact null |
| B5 | CPU runtime bundle | Read only network isolated launch under budgets |
| B6 | Dashboard and rainfall impact | New user shock drives live maps and indicators |
| B7 | Final evidence and brief | Scan reviewed final checkpoint frozen and docs complete |

### T01 Validate the complete array path

A marked cell should remain the same cell from disk to screen.

Classification: P0 | Derived acceptance test

Requirement: Test each channel and grid corner through transforms request model wrapper response and UI.

Acceptance checks: Assert coordinates and physical unit round trips; reverse display rows only at render boundary.

Evidence to collect: Automated array and UI checks

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### T02 Verify all horizon boundaries

Short and long supported runs should return exactly the requested days.

Classification: P0 | Derived acceptance test

Requirement: Direct requests for 1 10 14; malformed 0 15 bool fractional values fail clearly.

Acceptance checks: No hidden ten step assumption outside official client; first target always next day.

Evidence to collect: HTTP boundary tests

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### T03 Test exact official shocks

The preset buttons and evaluation must apply the same tensor.

Classification: P0 | Derived acceptance test

Requirement: Compare generated masks and values against scoring.make_shock on fixed physical inputs.

Acceptance checks: 144 Bay cells and 120 Arabian cells; no unintended channels changed; negative winds weaken correctly.

Evidence to collect: Tensor equality tests

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### T04 Verify score boundaries

Tiny comparison mistakes should not change benchmark results.

Classification: P0 | Derived acceptance test

Requirement: Use synthetic arrays at 10 rain, temperature bounds, 0.4 and 2.5 variance ratios, null tolerance and localization boundary.

Acceptance checks: CSI uses >10; published helper boundaries reproduced; rainfall output target >=0 stricter than helper tolerance.

Evidence to collect: Metric regression suite

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### T05 Prove real zero shock equality

No change must mean no difference across requests.

Classification: P0 | Derived acceptance test

Requirement: Prime zero prime in varied order and both wire formats after warmup.

Acceptance checks: Exact numeric equality target; official normalized difference<=0.001; no hidden random state.

Evidence to collect: Null regression output

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### T06 Test real propagation without artifacts

A local effect must evolve through the model itself.

Classification: P0 | Derived acceptance test

Requirement: Evaluate exact causality_checks across held out weather windows, amplitudes and new boxes.

Acceptance checks: Report near fraction outside energy growth far fraction maximum normalized difference and pass flags.

Evidence to collect: Sensitivity report

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### T07 Rehearse final runtime

The submitted bundle should work on its own.

Classification: P0 | Derived acceptance test

Requirement: Fresh offline read only run with four cores six GB CPU; no existing cache; real resolved weights.

Acceptance checks: Readiness within120 seconds; ten step requests each<5 seconds; output<80 MiB; no redirect; stable repeated service.

Evidence to collect: Sandbox transcript and latency distribution

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### T08 Test live UI failure and provenance

Users must see current results and honest failures.

Classification: P0 | Derived acceptance test

Requirement: Change input or shock then run; simulate backend failure; export and replay scenario.

Acceptance checks: No stale response labelled new; maps synchronized; impact recomputed; all assets offline.

Evidence to collect: End to end test

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### T09 Check data partition integrity

Training and evaluation must not share target windows.

Classification: P0 | Derived acceptance test

Requirement: Assert every full window belongs to one chronological split; check scaler and threshold fit scope.

Acceptance checks: No overlaps across splits or future informed preprocessing; final retraining policy documented.

Evidence to collect: Leakage assertions

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### T10 Audit packaging and scanner behavior

Every dependency and artifact must have a justified purpose.

Classification: P0 | Derived acceptance test

Requirement: Run unchanged repo_scan on exact final submission and inspect inference_files.

Acceptance checks: No forbidden sources in import closure, no multi year archives, real local checkpoint and separated UI training.

Evidence to collect: Scan JSON and dependency graph

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

## 25 Instructions to the implementation LLM

Build from scratch within the event and this specification. First inspect local instructions and pin official tooling. Do not invent dataset values, trained weights, accuracy, judge outcomes or causal validation. Do not declare completion with persistence as the final engine. Start with a real minimal training run and API, then iterate against recorded benchmarks. Keep all scientific claims tied to metrics and limitations.

Implement tests before or alongside the relevant behavior. Keep defaults explicit in configuration. Separate training and inference dependency graphs. Do not download data at runtime, call external weather APIs, infer hidden dates, ship weather archives, conceal scanner violations or fabricate shock response. Preserve strict physical units and channel order. Add optional features only after core gates pass.

For every completed stage provide changed files, commands run, data and checkpoint hashes, metrics, failing cases, remaining assumptions and next gate. A missing trained checkpoint or missing dataset is a real dependency to report, not a reason to generate dummy performance. If training compute is limited, report measured progress and retain a valid small learned candidate rather than claiming unrun training.

Definition of done: all P0 acceptance cases pass on the final artifacts; official validator and repo scanner reviewed; measured held out model skill and both shock diagnostics available; live offline dashboard and one impact workflow work; brief fits two pages; README reproduces train evaluate serve dashboard; final public repository contains real local weights and static artifacts; all unresolved organizer choices are listed without pretending they were settled.

## 26 Pinned official links

README.md https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/README.md

docs/R1_CONTRACT.md https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/docs/R1_CONTRACT.md

monsoon_r1/contract.py https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/monsoon_r1/contract.py

monsoon_r1/client.py https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/monsoon_r1/client.py

monsoon_r1/scoring.py https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/monsoon_r1/scoring.py

monsoon_r1/schema_validator.py https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/monsoon_r1/schema_validator.py

monsoon_r1/repo_scan.py https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/monsoon_r1/repo_scan.py

monsoon_r1/build_dataset.py https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/monsoon_r1/build_dataset.py

monsoon_r1/stats.py https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/monsoon_r1/stats.py

monsoon_r1/template/serve.py https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/monsoon_r1/template/serve.py

pyproject.toml https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/pyproject.toml

NOTICE https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/NOTICE

LICENSE https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/LICENSE

.gitignore https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/blob/689c8798bbff7f318a1e74878a6985abc646080a/.gitignore

Release metadata and assets https://github.com/OfficialAbhinavSingh/yug-monsoon-kit/releases/tag/v1.0.0

## 27 Product workflow additions from architecture comparison

These additions strengthen product orchestration and developer handoff without changing the official API or scoring. They supplement sections 1 through 26. The scientific model, scoring thresholds and artifact rules remain authoritative. Multi scenario orchestration is a product feature; the grader still sends independent ordinary simulate requests.

### P01 Provide a validated input initialization workflow

Users need a clear way to supply the three observed days before running a forecast.

Classification: P1 | Recommendation

Requirement: Provide a product adapter that accepts a canonical JSON history plus phase, or a compatible NetCDF from which exactly three consecutive days are selected. Keep parsing and uploads outside the official simulate path. Validate exact grid, channel labels, physical units, date continuity and finite values. Reject incompatible grids rather than silently regrid.

Acceptance checks: Display selected dates when available, channel units and coverage before Run. Reject ragged arrays, missing channels, shifted coordinates and nonfinite values. If dates are absent require the phase explicitly. Do not infer units from numerical magnitude alone.

Evidence to collect: Upload fixtures and initialization end to end tests.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### P02 Include a minimal demonstration input

A judge should be able to explore the product without preparing a file.

Classification: P1 | Recommendation

Requirement: Bundle one clearly labelled three day sample from permitted training years with phase, coordinate schema, provenance and hash. This contains inputs only, not prerecorded forecast outputs. Store as small canonical JSON, subject to organizer guidance on example input assets. The evaluator never selects this sample implicitly.

Acceptance checks: Clicking Demo loads inputs and makes a fresh model call. No hidden year data, target forecast archive or preset output. User supplied official requests always take precedence. Explain sample provenance in README.

Evidence to collect: Demo fixture manifest and fresh call trace.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### P03 Manage independent alternate scenarios

Compare several what if experiments while keeping the original weather identical.

Classification: P1 | Recommendation after core gates

Requirement: After single branch qualification, support Prime and multiple named independent branches. All share immutable input hash, phase, horizon, model hash and transform version. Each owns a delta tensor and output. No scenario chaining in initial release. Limit active branches to three initially as an internal resource policy, configurable after profiling.

Acceptance checks: Create A then B then rerun A; A matches. Editing a scenario invalidates its old output. Changing base history horizon or model marks all dependent outputs stale. Comparisons reject mismatched context hashes.

Evidence to collect: Scenario state isolation and invalidation tests.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### P04 Define scenario lifecycle and resource limits

The interface should show whether each simulation is waiting running finished or failed.

Classification: P1 | Recommendation

Requirement: Use states draft queued running succeeded failed stale. Store immutable scenario configuration snapshot per run and a run identifier. Execute one engine job at a time initially, or profile bounded concurrency; no unbounded fanout. Keep histories and outputs in bounded memory or temporary storage only. Official benchmark calls must remain independent and responsive.

Acceptance checks: Double click does not enqueue duplicate identical jobs. A late response cannot replace newer edited scenario results. Cancellation may stop display or queued work without promising interruption of an active CPU kernel. Restart clears temporary state unless explicit export was requested.

Evidence to collect: Lifecycle tests, bounded memory rehearsal and stale response tests.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### P05 Separate the product adapter from the benchmark server

Extra dashboard features should not change how the judge calls the model.

Classification: P1 | Recommendation

Requirement: Keep official POST health and simulate unchanged. Product adapter may expose metadata, input validation, scenario creation/run/status, comparison and rainfall computation. Prefer a separate process for upload parsing and scenario management; keep plotting training and data acquisition outside inference imports. The dashboard forecast values still originate from own official simulate or the identical engine wrapper, never a second weather implementation.

Acceptance checks: Freeze a versioned product schema before UI integration. Run official validator with product UI disconnected. Compare adapter generated results to the official engine for identical inputs. No authentication or product fields required for benchmark calls.

Evidence to collect: Product OpenAPI schema, parity tests and import graph.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### P06 Coordinate implementation through stable contracts

The ML backend and frontend workstreams should agree on formats before connecting them.

Classification: P1 | Recommendation

Requirement: Assign ownership for data/model artifacts, engine/API, and dashboard/impact integration. Use one channel/grid/units schema and shared example requests. Development mocks must be conspicuously marked and disabled in production. Do not create separate conflicting artifact manifests across teams.

Acceptance checks: Contract changes require matching fixture and integration updates. Production startup fails if mock mode or placeholder weights are configured. Final acceptance tests exercise the real checkpoint.

Evidence to collect: Ownership map, versioned fixtures and mock removal check.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

### P07 Extend impact indicators only when they add supported value

Consecutive wet or dry days can make rainfall comparisons more useful without inventing a flood model.

Classification: P2 | Recommendation

Requirement: After rainfall extension is complete, optionally report longest consecutive days with regional mean rain below declared threshold and consecutive heavy rainfall days. Distinguish regional mean events from fraction of grid cells exceeding threshold. Flood related screening and agriculture related views reuse transparent indicators rather than introducing unvalidated probabilities or yield estimates.

Acceptance checks: Sequences reset on a non qualifying day; test all dry all wet alternating and boundary cases. A seasonal anomaly requires a documented training derived seasonal baseline; branch difference alone is not climatological anomaly.

Evidence to collect: Indicator formulas and sequence tests.

Audit result: Not checked / Pass / Partial / Fail / Not applicable. Owner: __________  Evidence link: __________  Fix: __________

## 28 Product adapter data models

BaseContext fields: schema_version, input_history_hash, grid_hash, phase, steps, model_hash, transform_version, source_provenance and optional observed_dates. ScenarioConfig fields: scenario_id, name, base_context_hash, physical_delta_hash, physical_delta, optional region_geometry, intervention_description and revision. ScenarioRun fields: run_id, scenario_revision, state, started_at, completed_at, error, rollout, timing and output_hash. Timestamps are operational metadata in the product layer, never input for weather lookup.

Comparison must verify matching BaseContext and completed current revisions before computing alternate minus Prime. Export includes all inputs needed for deterministic replay and separates raw units from display labels. Bound upload bytes before parsing, parse non executable formats only, store temporary uploads under /tmp, reject archive path traversal if archive support is ever added, and avoid logging full climate tensors. Actual upload limits must be configured and tested against supported file sizes rather than assumed.

Suggested product endpoints are design choices rather than required routes: GET metadata; POST inputs/validate; POST scenarios; POST scenarios/{id}/run; GET scenarios/{id}; POST compare; POST impact/rainfall. Prefer computing forecast verification in offline evaluation tooling; a live forecast cannot produce RMSE without independent future ground truth. Diagnostics endpoints must distinguish sensitivity measurements from truth based forecast accuracy.
