# Candidate Decision Audit — C3-A vs C5-A

**Decision: keep C3-A as incumbent; do not promote C5-A yet.** C5-A is a credible, isolated challenger with a small forecasting gain, but the improvement is not yet shown to be robust and it trades away the only positive heavy-rain aggregate contribution while worsening Bay stability. C3-A remains the more defensible release candidate pending one pre-registered, validation-only follow-up.

## Integrity audit

| Check | C3-A | C5-A | Result |
| --- | --- | --- | --- |
| checkpoint SHA-256 | 502956…a55dde8 | 35d2a…8e51e9 | report hashes match checkpoint files |
| transforms SHA-256 | 85b557…1269af | same | matched |
| static SHA-256 | fa31be…519031bd | same | matched |
| grid / architecture / channel order | same | same | matched |
| dataset SHA-256 | f37bdb…7903b | same | matched |
| validation split hash | 86bb7c…5e0a0f | same | matched |
| evaluator | benchmark.py V4-A | same | matched |
| validation windows / failures | 718 / 0 | 718 / 0 | matched |
| sealed 2020–21 test use | none recorded | none recorded | not used |

The current branch is feat/vicky-science at 666ccae. The prior expected commit advanced by a committed transform line-ending and manifest-integrity fix; the current C3-A and C5 manifests agree with that fix. C5-A uses the same model family, seed, optimizer, data, and 30-epoch 1→2→4→8→10 curriculum as C3-A. Its sole intended modeling difference is t2m state-loss weight 1.00 → 1.10.

## Forecast comparison

| Validation metric | C3-A | C5-A | C5-A minus C3-A |
| --- | ---: | ---: | ---: |
| forecast points | 9.6354 | **9.7469** | +0.1115 |
| mean skill | 0.037973 | **0.038988** | +0.001015 |
| RMSE points | 9.4932 | **9.7469** | +0.2537 |
| CSI points | **0.1422** | 0.0000 | -0.1422 |
| mean CSI skill | **+0.000948** | -0.003823 | -0.004771 |
| Day-1 / 4 / 8 / 10 t2m skill | .1291 / .0229 / -.1323 / -.1792 | **.1350 / .0310 / -.1143 / -.1582** | all improve |
| Day-1 / 4 / 8 / 10 TP CSI | .5214 / .3447 / .3073 / .2951 | .5217 / .3434 / .3030 / .2912 | +.0002 / -.0013 / -.0043 / -.0039 |
| Day-8 TP variance ratio | .4992 | .4831 | -0.0161 |
| day-8 anti-blur points | 10.0 | 10.0 | unchanged |

C5-A improves temperature skill consistently at all scored leads and modestly improves aggregate RMSE skill. The result is a plausible t2m/rainfall allocation trade-off: upweighting temperature reduces its RMSE but shifts shared-capacity optimization enough to reduce later heavy-rain discrimination. All rainfall variance ratios remain within the published anti-blur range; this is a rain-event skill regression, not a blur or physical-validity failure.

The saved reports contain aggregate per-lead errors and per-window variance ratios, but not per-window forecast-error or CSI contributions. A paired bootstrap confidence interval for the score delta cannot be reconstructed honestly. The C5 qualification report provides C5-only 14-day block summaries, which do not establish a paired C3-vs-C5 interval. Therefore the +0.1115 point gain is not demonstrated as statistically robust.

## Shock and safety comparison

| Validation shock metric | C3-A | C5-A | Assessment |
| --- | ---: | ---: | --- |
| physical-valid / null-exact windows | 718 / 718 | 718 / 718 | preserved |
| Bay propagation / passed-all | 707 / 703 | 711 / 696 | propagation up; stability-driven total down |
| Bay stable | **714** | 700 | regression of 14 windows |
| Arabian propagation / passed-all | 55 / 55 | 71 / 70 | improvement, but not an optimization target |
| Arabian stable | 701 | 699 | small regression |
| mean causality / 15 | 13.1851 | 13.1955 | negligible +0.0104 |
| no teleport / localized | 718 / 718 | 718 / 718 | preserved |

C5-A is physically safe and remains deterministic. It improves Arabian propagation, but that is a secondary result and does not justify promotion. The Bay stability regression is real in aggregate counts. Sample failures are intentionally excluded from this inference because they store only the first five failures, not a complete failure distribution.

## Requirements audit

- **Published hard requirements:** valid hidden outputs, beat repeat-yesterday at Day 4, a sensible shock response, valid physical ranges, original fixed shock/scoring definitions, and no sealed-test tuning.
- **Internal conservative safeguards:** exact null equality; all validation trajectories physically valid, localized, and non-teleporting; day-8 variance ratios in [0.4, 2.5]; no meaningful short-lead/rainfall regression.
- **Diagnostics, not published hard gates:** validation forecast points, mean skill, 718-window shock counts, V4-D propagation decomposition, and C5 block summaries.
- **Unknown:** hidden-window distribution and final aggregation/hard-gates. Validation proxy gains cannot guarantee qualification.

## Promotion decision

1. **C3-A should remain incumbent.**
2. **C5-A shows a small, credible but not yet meaningful enough scientific improvement.** It improves temperature and aggregate RMSE, but loses the positive CSI component and Bay stability.
3. **The CSI loss is not acceptable for automatic promotion.** It is small at each lead but changes the aggregate CSI contribution from positive to zero; heavy-rain skill is a separately scored scientific behavior.
4. **C3-A has the stronger present balance** of overall forecast quality, late-lead rain CSI, Bay stability, and intervention robustness. C5-A is a useful Pareto probe, not a replacement.
5. **Missing evidence:** paired block-bootstrap score differences, complete per-window outcome records, and a second seed or pre-registered validation replication.
6. **Prospective promotion rule:** pre-register it before another run: improve C3-A forecast points and mean skill; retain non-negative mean CSI skill and no scored-lead CSI decline greater than 0.015; preserve all physical/null/locality checks; and do not reduce Bay passed-all or stability counts. Report paired 14-day moving-block bootstrap intervals from retained per-window contributions.

## One next experiment: C5-B, t2m weight 1.05

**Hypothesis:** C5-A 1.10 t2m weight lies beyond the local rain/temperature Pareto knee. A 1.05 weight can retain some long-lead t2m improvement while avoiding C5-A negative aggregate CSI skill and Bay-stability regression.

**Controlled variable:** only channel weight 0, 1.10 → 1.05. Preserve C3-A architecture, seed 42, optimizer, 30-epoch curriculum, transforms, splits, and all other loss weights.

**Budget and baseline:** same RTX-4060 budget as C3-A/C5-A; baseline C3-A, with C5-A retained as dose-response context. Do not train until this plan is explicitly approved.

**Success:** all prospective promotion criteria above, plus improved Day-8 and/or Day-10 t2m skill relative to C3-A. **Failure:** no forecast-point/mean-skill gain, negative mean CSI skill, Bay stability/passed-all regression, or no meaningful t2m gain. Either outcome resolves the weight-allocation hypothesis without architecture churn.

## Files and commands

This audit created only this report. Read-only checks executed: Git branch/status/log, SHA-256 comparisons of candidate checkpoints and artifacts, JSON provenance comparisons of validation/shock reports, and source inspection of the PRD plus evaluation code. No training, candidate artifact overwrite, serving change, or sealed-test evaluation was performed.

