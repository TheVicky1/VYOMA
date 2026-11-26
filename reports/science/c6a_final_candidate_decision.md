# C6-A Final Candidate Decision Report

**Decision:** **`RETAIN C3-A`** (Incumbent `MonsoonResCNN` remains active; C6-A `MultiScaleBranchResCNN` is **not** promoted due to a statistically significant Bay of Bengal `warm_ocean` stability/propagation regression, despite strong V4-A forecasting and Arabian `monsoon_stall` gains.)

---

## 1. Execution, Resume & Artifact Integrity
- **Partial Checkpoints Preserved:** Original partial checkpoints in `checkpoints/candidates/c6/c6a/` were backed up read-only to `checkpoints/candidates/c6/c6a_partial_backup/` before resuming:
  - `resume_stage1_h1.pt` (`stage_idx=0, epoch=6, global_step=894`): `9862c48a508468b65830a64e5af66414f3772655e718b4f8d542cfeb8d376558`
  - `resume_stage2_h2.pt` (`stage_idx=1, epoch=4, global_step=1490`): `d1121efca45403d6aebceed5165bf4cb82a041b8f46cec9ba4c3dfd7d05c7ab6`
  - `resume_stage3_h4.pt` (`stage_idx=2, epoch=4, global_step=2086`): `c132237336593249a5229281cda1cb07f72ac1c49eaf66312f3356c0360e666b`
- **Orphaned Processes Cleaned:** Three competing `train_c3.py --config configs/ml/c6a.yaml` processes from an earlier attempt (PIDs `3032`, `5416`, `20700`) were terminated after causing an initial CUDA OOM (`task-1436`), freeing `7,106 MB` VRAM.
- **Exact Resume Verification:** `tests/science/test_c6a_resume.py` (`3/3` passed) verified exact SHA-256, history, optimizer, scheduler, and RNG equivalence for stage-boundary and mid-stage resume, and rejection of cross-architecture/corrupt/missing-state checkpoints.
- **Resumed GPU Training (`task-1450`):** Resumed from `resume_stage3_h4.pt` on `NVIDIA GeForce RTX 4060 Laptop GPU` (`torch 2.14.1+cu126`, `CUDA 12.6`), completing Stage 4 (`h=8`, epochs `1..8`, `val=0.2800 -> 0.2653`) and Stage 5 (`h=10`, epochs `1..8`, `val=0.2838 -> 0.2778`) in `504.45 s` (`peak_vram_mb = 3052.26 MB`).
- **Final C6-A Artifact (`artifacts/candidates/c6/c6a`):**
  - `checkpoints/candidates/c6/c6a/model.pt` SHA-256: `f55569a2449dea97bc2cd360967e60b864aace83e7cad2fc82350afa4a918ba0`
  - Verified via public `load_engine("artifacts/candidates/c6/c6a", device="cpu")` -> `MultiScaleBranchResCNN` (`179,286` params), deterministic 1-step & 10-step rollouts.
- **Data Boundary & Protected Checkpoints:**
  - `train=4748 (2005-2017)`, `val=730 (2018-2019, 718 windows)`; sealed `2020-2021` test split (`731` days) was never materialized or evaluated.
  - C3-A `checkpoints/model.pt`: `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8` (unchanged).
  - C5-A `checkpoints/candidates/c5/c5a_retry/model.pt`: `35d2a35c0b98f0c53d884546d975616ccc7c1f47929391a16d3b3684f48e51e9` (unchanged).

---

## 2. V4-A Forecast & V4-B Shock Comparison (718 Validation Windows)
Source: `reports/science/c6a_v4_comparison.json`, `reports/science/c6a_val_benchmark.json`, `reports/science/c6a_shock_benchmark.json`.

| Metric | C3-A (Incumbent) | C5-A (Challenger) | C6-A (`MultiScaleBranchResCNN`) |
|---|---:|---:|---:|
| Forecast Points (`rmse_pts + csi_pts`) | `9.6354` | `9.7469` | **`11.7890`** |
| Mean Skill Score (`mean_ss`) | `+0.03797` | `+0.03899` | **`+0.04557`** |
| Mean CSI Skill (`mean_csi_skill`) | `+0.00095` | `-0.00382` | **`+0.00265`** |
| Day-1 `t2m` RMSE (K) | `0.9153` | **`0.9088`** | `0.9117` |
| Day-8 / Day-10 `t2m` RMSE (K) | `1.9954 / 2.0716` | **`1.9641 / 2.0329`** | `1.9926 / 2.0678` |
| Day-1 `tp` RMSE (mm/day) | `4.4790` | `4.4771` | **`4.3798`** |
| Day-1 / Day-4 `tp` CSI (`>=10 mm/d`) | `0.5214 / 0.3447` | `0.5217 / 0.3434` | **`0.5263 / 0.3486`** |
| Day-10 `tp` CSI (`>=10 mm/d`) | `0.2951` | `0.2912` | **`0.2968`** |
| V4-B Mean Causality Points (/15) | `13.185` | **`13.196`** | `13.120` |
| Bay `warm_ocean` `passed_all` | **`703 / 718`** (`97.9%`) | `696 / 718` (`96.9%`) | `617 / 718` (`85.9%`) |
| Bay `warm_ocean` `stable` / `propagates` | **`714 / 707`** | `700 / 711` | `686 / 634` |
| Bay `warm_ocean` `max_z_overall` | **`6.48`** | `7.19` | `10.99` |
| Arabian `monsoon_stall` `passed_all` | `55 / 718` (`7.7%`) | `70 / 718` (`9.7%`) | **`119 / 718`** (`16.6%`) |
| Arabian `monsoon_stall` `stable` / `max_z` | `701` / `22.63` | `699` / `19.85` | **`713`** / **`10.37`** |
| Zero-shock exact control | `718 / 718` (`0.0`) | `718 / 718` (`0.0`) | `718 / 718` (`0.0`) |

---

## 3. Paired 14-Day Moving-Block Bootstrap (`2,000` Replicates, Seed `20261126`)
Source: `reports/science/c6a_bootstrap_comparisons.json`.

| Metric (`C6-A - C3-A`) | Mean Diff | 95% Block-Bootstrap CI | Distinguishable from 0? |
|---|---:|---|---|
| `t2m_day1_rmse` (K) | `-0.0049` | `[-0.0097, -0.0003]` | **Yes** (C6-A better) |
| `tp_day1_rmse` (mm/day) | `-0.0715` | `[-0.1206, -0.0272]` | **Yes** (C6-A better) |
| `t2m_day8_rmse` (K) | `+0.0021` | `[-0.0159, +0.0198]` | No |
| `t2m_day10_rmse` (K) | `+0.0019` | `[-0.0184, +0.0238]` | No |
| `tp_day1_csi` | `+0.0051` | `[-0.0005, +0.0110]` | No (marginal) |
| `t2m_day10_var_ratio` | `+0.0118` | `[+0.0057, +0.0187]` | **Yes** (C6-A sharper) |
| `tp_day10_var_ratio` | `+0.0268` | `[-0.0024, +0.0546]` | No (marginal) |
| `bay_warm_ocean_max_z` | `+0.2598` | `[+0.1036, +0.4342]` | **Yes** (C6-A **worse** stability) |

- **vs C5-A:** C6-A improves Day-1 `tp` RMSE (`-0.0760`, CI `[-0.1273, -0.0298]`), Day-1 `tp` CSI (`+0.0089`, CI `[+0.0040, +0.0153]`), and Day-10 `tp`/`t2m` variance ratios, while C5-A is better on Day-8/10 `t2m` RMSE (`+0.0313` / `+0.0358 K`, CI `> 0`).

---

## 4. Trained Architecture & Operational Diagnostics
- **Learned ERF (`reports/science/c6a_trained_architecture_diagnostics.json`):** On 24 validation windows, C6-A's Day-1 `tp(16,18)` Jacobian places `95.4%` within `r<=10` and `4.6%` at `11<=r<=18` (vs `100%` within `r<=10` for C3-A/C5-A), confirming active use of the dilation-3 branch.
- **No Dilation-3 Gridding Artifacts:** Day-1 `tp` residual finite-difference energy dropped from `18.32` (C3-A) to `14.48` (C6-A), Day-1 `tp` HF/LF spectral ratio dropped (`0.0117 -> 0.0106`), and `dilation3_lattice_contrast` (`~0.19–0.28`) matches C3-A/C5-A.
- **Operational (`reports/science/c6a_serving_benchmarks.json`):** `load_engine` `27.1 ms`, 10-step CPU rollout `102.4 ms` mean (`151.8 ms` max < `5,000 ms`), `tracemalloc` peak `1,013.7 KB`, serialized JSON `1.24 MiB` (< `80 MiB`), exact determinism (`True`). Note: server-level FastAPI latency was not measured in `monsoon-venv` (lacks `fastapi`).

---

## 5. Final Recommendation: `RETAIN C3-A`
C6-A validates the multi-scale hypothesis for precipitation skill, variance preservation, and Arabian `monsoon_stall` propagation without gridding artifacts, **but** its statistically significant Bay of Bengal `warm_ocean` regression (`passed_all` `617/718` vs `703/718`, `max_z_overall = 10.99` vs `6.48`) fails the "no unacceptable regressions" promotion gate. Retain **C3-A** in production and preserve **C6-A** as an isolated candidate artifact for future stability-constrained investigation.

