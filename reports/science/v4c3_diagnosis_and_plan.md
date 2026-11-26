# V4-C3 — Controlled Long-Horizon Diagnosis & Experiment Plan

## 1. Frozen Baseline Hashes (Verified)

All three prior checkpoints are verified intact and will not be overwritten:

| Candidate | Path | SHA256 |
| --- | --- | --- |
| **H1** | `checkpoints/model.pt` | `b27bcf19ee324ed5ba478bf7b929b65ed6579d920f21cea508f47e5c91c7fc9a` |
| **C1** | `checkpoints/candidates/c1/model.pt` | `2d0de7a9c20e0883b6eb1c9e25550c44e3900d8f7463dc38f3738272c140f61a` |
| **C2** | `checkpoints/candidates/c2/model.pt` | `f80c6357ecc4b351d2ee5ffc739f9c64dc24adad0b23eb6f468a302edf1da098` |

## 2. Scientific Diagnosis of C1 vs. C2

### Why C2 Regressed Sensitivity
C2 simultaneously changed three factors relative to C1:
1. Channel weights `[1.3, 1.0, 1.0, 1.0, 1.0, 1.15]` (boosting `t2m` and `tcwv`).
2. Linear step weighting proportional to `k + 1` (heavily down-weighting early rollout steps `k = 0..2`).
3. Higher `lr_scale` and 6 epochs at `h = 8` and `h = 10`.

While C2 improved longer-horizon metrics (`8.92` forecast points, mean skill `+0.0357`, Day-8 `t2m` skill `-0.0751`), it regressed Day-1 rainfall CSI (`0.5232 -> 0.5075`) and severely degraded Arabian Sea shock propagation (`104/718 -> 33/718`, mean causality `13.339 -> 13.120`). Down-weighting early steps via `linear` step weighting weakened the model's immediate Day-1/Day-2 dynamical coupling to initial-condition perturbations.

### C1 Convergence & `t2m` Diagnostic
Inspecting `reports/science/c1_training_log.json` and evaluating C1 on the `2018–2019` validation windows reveals:
1. **C1 had not saturated at `h = 8` and `h = 10`:**
   - `h = 8` (4 epochs): `val_loss` decreased from `0.278352` to `0.271612` (`0.2784 -> 0.2798 -> 0.2734 -> 0.2716`), still dropping on the final epoch.
   - `h = 10` (4 epochs): `val_loss` decreased monotonically every epoch (`0.289508 -> 0.2857 -> 0.2852 -> 0.283234`), with no plateau reached.
2. **C1 `t2m` exhibits systematic cold bias drift rather than spatial collapse:**
   - `t2m` spatial variance ratio remains healthy across all leads (`day_1: 1.0021`, `day_4: 0.9968`, `day_8: 0.9818`, `day_10: 0.9724`).
   - `t2m` mean bias drifts cold with lead time (`day_1: +0.0112 K`, `day_4: -0.0810 K`, `day_8: -0.2210 K`, `day_10: -0.2313 K`), driving `t2m` RMSE growth (`0.8898 -> 1.6972 -> 2.0105 -> 2.1100 K`) and Day-8 `t2m` skill of `-0.1705` vs. 366-slot climatology.

## 3. Proposed Controlled Experiments

Both experiments preserve:
- Architecture: `MonsoonResCNN` (`179,286` parameters)
- Seed: `42`, `deterministic: true`, `batch_size: 32`, `grad_clip_norm: 1.0`
- Optimizer: `AdamW` (`lr=0.001`, `weight_decay=0.0001`), `CosineAnnealingLR` (`per_stage: true`)
- Uniform step weighting (`step_weighting: "uniform"`) to protect Day-1 skill and initial-condition sensitivity.
- Isolated output directories under `checkpoints/candidates/c3/` and `artifacts/candidates/c3/`.

### C3-A (`configs/ml/c3a.yaml`) — Primary Single-Factor Experiment
- **Change vs. C1:** Extend `h = 8` and `h = 10` rollout budget from `4` to `8` epochs each (`6 -> 4 -> 4 -> 8 -> 8`, 30 total epochs).
- **Unchanged vs. C1:** Exact C1 loss weights (`state_mse: 1.0`, `tp_l1: 0.15`, `gradient_l1: 0.10`, `tp_var: 0.05`), uniform channel weights, uniform step weighting, and C1 `lr_scale` schedule (`0.5, 0.3, 0.15, 0.1`).
- **Hypothesis:** Allowing `h = 8` and `h = 10` to converge without changing the loss objective or early-step weighting will reduce long-horizon `t2m` cold-bias drift and improve Day-8 skill while preserving C1's Day-1 CSI and shock propagation.

### C3-B (`configs/ml/c3b.yaml`) — Single-Factor `t2m` Weighting Ablation
- **Change vs. C1:** Apply a modest `t2m`-only channel weight (`channel_weights: [1.25, 1.0, 1.0, 1.0, 1.0, 1.0]`).
- **Unchanged vs. C1:** Exact C1 curriculum (`6 -> 4 -> 4 -> 4 -> 4`, 22 total epochs), uniform step weighting, and C1 `lr_scale` schedule.
- **Justification:** Separates the effect of `t2m` loss weighting from C2's `tcwv` boost (`1.15`) and `linear` step weighting, testing whether direct `t2m` emphasis alone corrects `t2m` drift without harming Arabian Sea wind propagation.

## 4. Estimated RTX 4060 GPU Runtime

Based on `reports/science/v4c_gpu_benchmark.json` (`batch_size=32`, RTX 4060 Laptop GPU, CUDA 12.6) and C1's observed runtime (`298.69s` for `6+4+4+4+4` epochs, peak VRAM `2648.5 MB`):

| Run | Curriculum (Epochs) | Est. GPU Runtime | Est. Peak VRAM |
| --- | --- | --- | --- |
| **C3-A** | `6 + 4 + 4 + 8 + 8` (30 ep) | **~490 s (~8.2 min)** | `~2,650 MB` |
| **C3-B** | `6 + 4 + 4 + 4 + 4` (22 ep) | **~300 s (~5.0 min)** | `~2,650 MB` |

## 5. Expected Trade-offs & Acceptance Criteria

- **Expected Trade-offs:**
  - C3-A: Longer `h = 8, 10` training may slightly soften Day-1 gradients if late-stage updates dominate, though keeping `lr_scale` at `0.15 / 0.10` and `step_weighting: "uniform"` mitigates this.
  - C3-B: Emphasizing `t2m` (`1.25x`) slightly reduces the relative weight on `u850`, `v850`, `z500`, `q700`, and `tp`, which could mildly trade off wind or rainfall skill.
- **Acceptance Criteria (evaluated on `2018–2019` validation, `2020–2021` test remains sealed):**
  1. **Long-horizon improvement over C1:** Improve Day-8 `t2m` skill vs. climatology above C1's `-0.1705`, and increase forecast diagnostic points above C1's `7.56` and mean skill above `+0.0303`.
  2. **Day-1 preservation:** Maintain Day-1 rainfall CSI close to C1 (`>= 0.515`, avoiding C2's drop to `0.5075`).
  3. **Shock sensitivity preservation:** Maintain mean causality score near C1 (`>= 13.25 / 15`) and Arabian Sea propagation well above C2 (`>= 90 / 718`, avoiding C2's collapse to `33 / 718`).

