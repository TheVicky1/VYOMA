# C4 Phase 2 — Natural-Analogue Supervision Research

**Status:** completed as a read-only research study. No model, checkpoint, transform, split, official helper, or training behavior was changed.

## Executive conclusion

Historical analogues contain a small but measurable signal for **ordinary one-day, region-mean observed transitions**. They do **not** identify the causal response to an externally imposed localized intervention. The current evidence is therefore insufficient to create a paired counterfactual training target or to authorize C4 training.

The appropriate use of this result is diagnostic: it can help characterize the predictability and support of background regimes. It must not be represented as a label for an Arabian Sea intervention branch.

## Provenance and boundaries

- Repository: `feat/vicky-science` at `0959d60cb67729072559ab53ff4e898cf5d4f795`.
- Active C3-A checkpoint and artifacts were verified unchanged.
- Dataset: pinned `india_climate_train.nc`, SHA-256 `f37bdb…7903b`.
- Only 2005–2017 observations were loaded. The sealed 2020–2021 partition was not accessed.
- The diagnostic script is [diagnose_c4_natural_analogues.py](../../scripts/science/diagnose_c4_natural_analogues.py); detailed values are in [c4_natural_analogue_diagnostics.json](./c4_natural_analogue_diagnostics.json).

## What observational data can identify

The dataset observes atmospheric states and their subsequent evolution. It can identify conditional associations such as “among earlier dates with similar state summaries and season, what one-day changes followed?” It cannot identify the response to an unobserved intervention, because the historical transitions include jointly evolving forcing, circulation, boundary conditions, and unmeasured atmospheric state.

Specifically, the supplied channels expose temperature, rain, surface wind, pressure, TCWV, land/sea mask, orography, and day-of-year. They do not expose the full three-dimensional circulation, ocean state, radiative forcing, boundary-layer structure, or an intervention assignment mechanism. Seasonal matching and wind matching reduce only observed confounding; they do not establish exchangeability under an imposed shock.

A natural transition whose wind changed is consequently not equivalent to “the same state with a wind perturbation applied.” Treating it as such would conflate correlation with an interventional causal effect.

## Methods evaluated

### State-space nearest-neighbour ensemble

A final-day representation used observed means and standard deviations for all six channels over the full grid, Arabian box, and Bay box. It deliberately uses no future data. Donors were 2005–2015; held-out training-only queries were 2016–2017. This year separation prevents self-matching and outcome leakage. Donors were season-matched by circular day-of-year windows (±31 or ±61 days), and selected only from initial-state distance.

The predicted quantity was the **observed next-day regional-mean change**, not a counterfactual field. Feature standardization used donors only. This low-dimensional representation is intentionally conservative: it tests whether even a basic, non-leaking analogue signal exists; it does not claim full-field analogue equivalence.

### Natural transition / conditional-distribution approach

The k-neighbour mean is an estimate of a conditional distributional centre for ordinary transitions. It carries no intervention assignment and no perturbation-response pairing. It could only become a scientific target after a separate causal identification argument, which is absent here.

### No counterfactual supervision

This remains the preferred current option. C3-A's ordinary forecasting objective is observed-data supervised and does not require treating historical variability as an intervention label.

## Diagnostics and negative controls

All results are normalized by donor-only response standard deviations and use 730 held-out training dates. They are temporally autocorrelated daily samples, not 730 independent atmospheric events.

| Matching setting | Nearest ensemble RMSE | Persistence RMSE | Relative to persistence | Interpretation |
| --- | ---: | ---: | ---: | --- |
| k=1, ±31 days | 1.2405 | 0.9913 | 1.251 | single analogues are unstable and worse |
| k=5, ±31 days | 0.9788 | 0.9913 | 0.987 | marginal improvement |
| k=10, ±31 days | 0.9451 | 0.9913 | 0.953 | best result; modest ordinary-transition signal |
| k=10, ±61 days | 0.9456 | 0.9913 | 0.954 | similar result; not highly sensitive to this seasonal window |

Season-matched random ensembles were worse than persistence (best 1.0321), and deliberately wind-mismatched ensembles were materially worse (best 1.1401). These controls show that state matching and Arabian background wind contain predictive information for the restricted ordinary-transition quantity. They do not validate a causal analogue.

The best k=10 result is stable across held-out training years in the reported aggregate MSE: 2016 = 1085.6, 2017 = 1130.6. This is only two year blocks and cannot establish broad robustness. The script reports nearest-distance distribution and unique-neighbour counts; no single donor is reused within a query ensemble, but donor reuse across temporally adjacent queries is expected.

## Required falsification outcomes

- **Random season-matched donors:** tests whether apparent benefit is merely seasonal climatology; it fails relative to matched k=10.
- **Wind-mismatched donors:** tests whether wind regime matters; it fails strongly, supporting regime dependence.
- **k=1 versus k=5/10:** tests sensitivity to arbitrary neighbour count; k=1 fails and k=5/10 improve, showing the result requires averaging rather than a unique analogue.
- **Persistence and seasonal conditional mean:** test whether the method adds information beyond simple ordinary-transition references. The best ensemble modestly beats both, but only for this reduced one-day outcome.

No official Arabian propagation score was inspected, optimized, or used as a target.

## Dependence, coverage, and limitations

The analysis uses 4,747 usable training-state dates and 730 held-out query dates. Daily observations are strongly autocorrelated; consecutive response windows share most physical history, and analogue reuse creates additional dependence. The effective number of independent synoptic events is much smaller than 730. The current diagnostic aggregates regions rather than testing full 32×36 fields, does not establish comparable support separately for every season/regime, and does not measure multiday response stability.

Arabian and Bay features are both present in the representation, but the experiment does not demonstrate equal analogue support for official Arabian-like and Bay-like interventions. It measures ordinary regional transitions, not a localized imposed disturbance. It also cannot rule out unobserved confounding or verify physical plausibility of a proposed counterfactual response across all six spatial fields.

## Counterfactual-supervision feasibility

**Decision: reject paired counterfactual supervision for C4 on the basis of current evidence.**

A potential target would be a distribution of *ordinary observed regional changes conditional on state*, not the response (f(x + \delta) - f(x)) to an intervention. Subtracting ordinary-branch outcomes or forcing a perturbed branch toward these values would be an unsupported causal leap. It could encourage collapse toward an ensemble mean, artificial damping, or an arbitrary spread pattern. Weighting by nearest-neighbour distance would quantify analogue support but would not repair this identification failure.

No loss coefficient, channel selection, region selection, or lead selection is proposed because each would turn a weak associative diagnostic into an unjustified counterfactual objective. Ordinary forecast examples should remain the only supervised examples unless a future methodology supplies an externally defensible intervention label or independently validated structural assumption.

## Recommendation

Keep C3-A active and do not implement C4 paired-loss training. Retain the diagnostic utility for future research, preferably expanded with pre-registered full-field, multiday, block-resampled tests before any causal claim. A future proposal must explain why its target identifies an intervention response rather than merely improving ordinary transition prediction.

