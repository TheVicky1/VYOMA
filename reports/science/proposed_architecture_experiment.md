# Proposed Architecture Experiment Plan (C6-A: `MultiScaleBranchResCNN`)

> **Status:** Proposed only — **NOT approved or executed**. C3-A (`50295697...`) remains the active H1 baseline.

## 1. Scientific Hypothesis
Replacing `ResidualBlock`'s single-scale `3×3` (`d=1`) first convolution with parallel `3×3` (`d=1`, `24` ch) + `3×3` (`d=3`, `24` ch) branches (preserving `179,286` parameters) will expand the effective receptive field from `r = 3–5` cells to synoptic scale (`RF 37×37`, `r = 18`), improving Day-8/10 `t2m` skill (`> -0.1323`) and regional moisture/wind propagation while preserving local `tp` detail and Bay of Bengal stability.

## 2. Single Controlled Change vs. C3-A
- **Changed:** `ResidualBlock` first conv split into parallel `Conv(48→24, k=3, d=1, p=1, replicate)` and `Conv(48→24, k=3, d=3, p=3, replicate)` concatenated to `48` channels, followed by `ChannelLayerNorm`, `GELU`, and the existing `Conv(48→48, k=3, d=1, p=1, replicate)`.
- **Unchanged (exact C3-A):**
  - Parameters: `179,286` (`+0.0%`)
  - Input/output contract: `3`-day history, `6` dynamic + `2` static + `2` phase channels, residual prediction
  - Seed: `42`, `batch_size: 32`, `AdamW (lr=0.001, wd=0.0001)`, `CosineAnnealingLR`
  - Curriculum: `6 → 4 → 4 → 8 → 8` (`30` epochs)
  - Loss: `state_mse=1.0`, `tp_l1=0.15`, `gradient_l1=0.10`, `tp_var=0.05`, `channel_weights=[1,1,1,1,1,1]`, `step_weighting="uniform"`
  - Data split: `2005–2017` train, `2018–2019` val (`718` windows), `2020–2021` sealed test.

## 3. Compute & Operational Impact Estimate
- **RTX 4060 Training Runtime:** `~600–650 s` (~10–11 min, `+15–20%` over C3-A's `530.15s` due to `d=3` memory access; peak VRAM `~2,700 MB`).
- **CPU 10-Step Inference Latency:** `~28.34 ms` (vs `23.23 ms` baseline — `176×` below the `5,000 ms` operational limit).

## 4. Required Ablations & Evaluation Protocol
- **Primary comparison:** `C6-A` vs. preserved `C3-A` (`50295697...`) on all `718` validation windows with paired 14-day moving-block bootstrap (`n_boot = 500`, identical blocks).
- **Optional follow-up ablation (only if C6-A succeeds):** `d=2` vs. `d=3` wide branch.

## 5. Acceptance & Hard Regression Guards
- **Acceptance targets:**
  - Day-8 `t2m` skill `> -0.110` (beating C3-A `-0.1323` with paired 95% CI `> 0`)
  - `forecast_points >= 9.75` and `mean_csi_skill >= 0.000`
  - Arabian `monsoon_stall` `propagates >= 70/718`
- **Hard regression guards (must NOT violate):**
  - Day-1 CSI `>= 0.518`, Day-4 CSI `>= 0.340`
  - Day-8 `tp` spatial variance ratio `>= 0.485` (all 6 channels in `[0.40, 2.50]`)
  - Bay `warm_ocean`: `stable >= 712/718`, `passed_all >= 700/718`
  - Physical validity `718/718`, `no_teleport 718/718`, `zero_shock == 0.0`
  - All `tests/science` pass; `2020–2021` test remains sealed.

