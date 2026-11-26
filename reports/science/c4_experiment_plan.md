# C4 Pre-Training Experiment Plan — Approval Required

**STOP: no C4 implementation or training is authorized until explicit approval.**

## Hypothesis and proposed C4-A

Start from exact C3-A (`502956…a55dde8`) with unchanged architecture. Pair an ordinary free-running branch with a copied history whose final day alone receives a sampled, training-only perturbation. Prime and alternate use the same model, phase, horizon, and transforms. No root artifact may be replaced.

Training perturbations would be diverse: wind attenuation (-20% to -40% local u10/v10) across Arabian-like and separated ocean boxes; warm/moist perturbations (+1.5 to +3 K, +5% to +15% TCWV) across Bay-like and separated boxes; and small local wind/moisture perturbations. Sampling must log family, magnitude, month, and background regime, and perturbed cases cannot dominate ordinary examples.

## Critical pre-training gate

There is no observed paired counterfactual ground truth. Therefore a loss on the model's own branch difference would be self-referential and could induce either collapse or fabricated persistence. No valid paired loss target is yet defined. Consequently, **C4-A training is not recommended yet**. First identify and validate an observationally derived natural-analogue target using train data only; if one cannot be defended, C3-A remains the final model.

## Required safeguards

- Refresh current-revision diagnostics with the original `causality_checks`.
- Retain the chronological split; do not tune on sealed 2020–21 data.
- Report year/season blocks because 718 daily windows overlap.
- Keep C3-A as the regression anchor and C4 in a new candidate directory.
- Do not use a loss that rewards fixed energy, fixed spread, or an official score.

## Provisional compute envelope

The existing architecture fits batch 32 on the RTX 4060 for ordinary training. A paired branch approximately doubles forward/backward work; begin a measured, training-only memory smoke test at batch 16. Do not use mixed precision or alter batch size/curriculum for a full run until parity and memory are measured. CPU inference remains unchanged.

## Predeclared candidate criteria

Against C3-A on the unchanged validation protocol: forecast points >= 9.3; mean skill >= 0.035; Day-1 CSI >= 0.515; no scored-lead CSI drop > 0.015; Arabian improvement explained by both propagation conditions rather than Day-1 peak; Bay propagation >= 690/718; and 718/718 physical-valid, localized, no-teleport, exact-null cases. Relevant day-8 variance ratios remain in [0.4, 2.5]. Improvement must appear in more than one season/regime block.

Any safety failure, material forecast/rain regression, artificial persistence, or artificial spreading rejects C4 and leaves C3-A active.

| Stage | Gate |
| --- | --- |
| current-revision diagnostic | establish whether a defensible supervision target exists |
| C4-A | explicit approval plus valid target |
| C4-B | only if C4-A clears all safeguards |
| C4-C | only if prior evidence justifies diversity changes |

