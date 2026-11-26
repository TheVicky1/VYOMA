# C6-A Post-Training Evaluation Plan

Use only the unchanged 2018–2019 validation protocol (718 windows), comparing C3-A, C5-A, and C6-A. Do not access 2020–2021.

## Fixed diagnostics

Forecast: official points and components; mean skill and CSI skill; RMSE/skill for all six channels at Days 1, 4, 8, 10; strict tp >10 CSI; per-window day-8/day-10 variance ratios.

Shocks: Bay and Arabian nonzero/localized/propagates/no-teleport/stable/physical-valid/passed-all counts, exact zero-shock identity, full failure-reason distributions, and channel/lead response energy.

Architecture: trained ERFs for t2m and tp at central and boundary cells, Day 1/4/8 sensitivity, TCWV-to-tp and wind-to-tp sensitivity, and spatial localization. These are sensitivity measures, not causal proof.

## Statistical plan

Persist per-window metric contributions for every candidate. Use identical 14-day moving blocks over the same ordered validation windows, fixed seed 20261126, and 2,000 bootstrap replicates. Report paired candidate-minus-C3-A percentile 95% intervals. Report 2018/2019 and JJAS/non-JJAS strata separately; do not call daily overlapping windows independent.

## Predeclared acceptance

C6-A must improve C3-A Day-8 t2m skill and forecast points, retain non-negative mean CSI skill, retain day-8 tp variance >=0.485 and all channels in [0.4,2.5], retain 718/718 physical/null/localized/no-teleport checks, and not reduce Bay stable below 712 or Bay passed-all below 700. It must also meet Arabian propagation >=70/718. Failure of any guard rejects C6-A regardless of a higher aggregate score.

