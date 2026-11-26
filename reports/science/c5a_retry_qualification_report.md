# C5-A (`c5a_retry`) Scientific Qualification Report (V4-A + V4-B)

## 1. Final Qualification Decision
**`QUALIFIED WITH LIMITATIONS`**

C5-A (`c5a_retry`) improves overall forecast skill (`9.6354 → 9.7469` pts, `mean_ss +0.037973 → +0.038988`), Day-8/10 `t2m` skill (`-0.1323 → -0.1143` and `-0.1792 → -0.1582`), and Arabian Sea `monsoon_stall` propagation (`55/718 → 71/718`) while preserving Day-1/Day-4 wind/temperature skill, `718/718` physical validity, and `0.0` zero-shock identity. However, `csi_pts` dropped (`0.1422 → 0.0000`, `mean_csi_skill +0.000948 → -0.003823`), Day-8 `tp` spatial variance damped slightly (`0.4992 → 0.4831`), Bay `warm_ocean` stability (`max_z <= 5.0`) decreased (`714/718 → 700/718`), and Day-8/10 `t2m` skill remains negative vs. climatology. **C3-A remains the active H1 integration baseline pending an explicit promotion decision.**

---

## 2. Provenance & Verification Commands
- **Candidate Checkpoint:** `checkpoints/candidates/c5/c5a_retry/model.pt` (`sha256: 35d2a35c0b98f0c53d884546d975616ccc7c1f47929391a16d3b3684f48e51e9`)
- **Parent / Active H1 Baseline (C3-A):** `checkpoints/model.pt` (`sha256: 502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`, unchanged)
- **Config:** [c5a_retry.yaml](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/configs/ml/c5a_retry.yaml) (single-factor `t2m` channel weight `1.00 → 1.10` on C3-A's `6→4→4→8→8` uniform-step-weighted curriculum)
- **Evaluation Commands (`2018–2019` val, `718` windows; `2020–2021` test sealed):**
  - `..\monsoon-venv\Scripts\python.exe scripts\science\evaluate_model.py --split val --artifact-dir artifacts\candidates\c5\c5a_retry --output reports\science\c5a_retry_val_benchmark.json`
  - `..\monsoon-venv\Scripts\python.exe scripts\science\evaluate_shocks.py --split val --artifact-dir artifacts\candidates\c5\c5a_retry --output reports\science\c5a_retry_shock_benchmark.json`
- **Machine-Readable Outputs:**
  - [c5a_retry_val_benchmark.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/c5a_retry_val_benchmark.json) (`718/718` windows, `0` failed)
  - [c5a_retry_shock_benchmark.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/c5a_retry_shock_benchmark.json) (`718/718` windows, `0` failed)

---

## 3. V4-A Forecast Comparison: C3-A vs. C5-A (`n = 718`)

### Aggregate Diagnostics
| Metric | C3-A | C5-A (`c5a_retry`) | Absolute Δ | Relative Δ |
| --- | ---: | ---: | ---: | ---: |
| **Forecast Points** | `9.6354` | **`9.7469`** | `+0.1115` | `+1.16%` |
| **RMSE Points** | `9.4932` | **`9.7469`** | `+0.2537` | `+2.67%` |
| **CSI Points** | **`0.1422`** | `0.0000` | `-0.1422` | `-100.0%` |
| **Mean Skill (`mean_ss`)** | `+0.037973` | **`+0.038988`** | `+0.001015` | `+2.67%` |
| **Mean CSI Skill** | **`+0.000948`** | `-0.003823` | `-0.004771` | — |

### Per-Lead Skill vs. Best Baseline (Persistence / Climatology)
| Lead | Channel | C3-A Skill | C5-A Skill | Δ Skill | C3-A RMSE | C5-A RMSE |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **Day 1** | `t2m` | `+0.1291` | **`+0.1350`** | `+0.0059` | `0.8916` | `0.8856` |
| **Day 1** | `tp` | `+0.2279` | **`+0.2283`** | `+0.0004` | `4.5490` | `4.5466` |
| **Day 1** | `u10 / v10` | `+0.1962 / +0.2522` | **`+0.2026 / +0.2545`** | `+0.0064 / +0.0023` | `0.8551 / 0.8245` | `0.8484 / 0.8219` |
| **Day 1** | `msl / tcwv` | **`+0.2894 / +0.2166`** | `+0.2854 / +0.2128` | `-0.0040 / -0.0038` | `138.55 / 2.8091` | `139.33 / 2.8226` |
| **Day 4** | `t2m` | `+0.0229` | **`+0.0310`** | `+0.0081` | `1.6708` | `1.6570` |
| **Day 4** | `tp` | **`+0.0344`** | `+0.0336` | `-0.0008` | `6.1404` | `6.1455` |
| **Day 4** | `u10 / v10` | `+0.1123 / +0.0802` | **`+0.1137 / +0.0819`** | `+0.0014 / +0.0017` | `1.4207 / 1.3219` | `1.4184 / 1.3193` |
| **Day 4** | `msl / tcwv` | **`+0.0816 / +0.1123`** | `+0.0797 / +0.1114` | `-0.0019 / -0.0009` | `255.81 / 5.4396` | `256.33 / 5.4456` |
| **Day 8** | `t2m` | `-0.1323` | **`-0.1143`** | `+0.0180` | `1.9450` | `1.9141` |
| **Day 8** | `tp` | `-0.0089` | **`-0.0073`** | `+0.0016` | `6.4167` | `6.4068` |
| **Day 10** | `t2m` | `-0.1792` | **`-0.1582`** | `+0.0210` | `2.0207` | `1.9848` |
| **Day 10** | `tp` | `-0.0161` | **`-0.0146`** | `+0.0015` | `6.4628` | `6.4534` |

### Heavy Rainfall (`tp > 10.0 mm/day`) & Day-8 Spatial Variance Ratios
| Lead | C3-A CSI (Skill) | C5-A CSI (Skill) | C5-A Hits / Misses / False Alarms |
| --- | ---: | ---: | --- |
| **Day 1** | `0.5214` (`+0.1321`) | **`0.5217`** (`+0.1326`) | `57,538 / 31,689 / 21,070` |
| **Day 4** | **`0.3447`** (`+0.0537`) | `0.3434` (`+0.0519`) | `40,880 / 48,378 / 29,778` |
| **Day 8** | **`0.3073`** (`-0.0002`) | `0.3030` (`-0.0064`) | `36,796 / 52,460 / 32,191` |
| **Day 10** | **`0.2951`** (`-0.0179`) | `0.2912` (`-0.0235`) | `35,496 / 53,743 / 32,649` |

- **Day-8 Spatial Variance Ratios (Target `[0.40, 2.50]`):**
  - C5-A: `t2m=0.9856`, `tp=0.4831`, `u10=0.7842`, `v10=0.7234`, `msl=0.8932`, `tcwv=0.9130` (all within `[0.40, 2.50]`; `tp` is `0.0161` lower than C3-A's `0.4992`).

### Year, Season & Regime Breakdown (`c5a_retry`, 14-day Moving-Block Bootstrap `n_boot=500`)
| Subset (`n`) | Day-8 `t2m` RMSE (Skill vs. Clim) | Day-8 `t2m` MSE 95% Block CI | Day-4 `tp` Skill vs. Persist | Day-1 / Day-8 `tp` CSI | Arabian `propagates` |
| --- | --- | --- | --- | --- | ---: |
| **2018** (`363`) | `1.9090` (`-0.1249`) | `[3.1670, 4.0058]` | `+0.2951` | `0.5267 / 0.3085` | `35 / 363` (`9.6%`) |
| **2019** (`355`) | `1.9193` (`-0.1040`) | `[3.2550, 4.0743]` | `+0.2732` | `0.5166 / 0.2977` | `36 / 355` (`10.1%`) |
| **JJAS** (`244`) | `1.6674` (`-0.1789`) | `[2.3963, 3.0761]` | `+0.2756` | `0.5743 / 0.3608` | `65 / 244` (`26.6%`) |
| **non-JJAS** (`474`) | `2.0294` (`-0.0943`) | `[3.7701, 4.3491]` | `+0.2938` | `0.4034 / 0.1770` | `6 / 474` (`1.3%`) |
| **SW Monsoon** (`204`) | `1.6295` (`-0.1724`) | `[2.2257, 2.9313]` | `+0.2750` | `0.5802 / 0.3745` | `64 / 204` (`31.4%`) |
| **NE Winter** (`263`) | `2.0615` (`-0.0778`) | `[3.7733, 4.5921]` | `+0.2794` | `0.3897 / 0.1208` | `0 / 263` (`0.0%`) |

---

## 4. V4-B Counterfactual Shock Comparison: C3-A vs. C5-A (`n = 718`)

| Check | C3-A Bay / Arabian | C5-A Bay / Arabian | Notes |
| --- | --- | --- | --- |
| **Nonzero** | `718 / 718` \| `718 / 718` | `718 / 718` \| `718 / 718` | Unchanged (`100%`) |
| **Localized (Day-1 near >= 0.60)** | `718 / 718` \| `718 / 718` | `718 / 718` \| `718 / 718` | Unchanged (`100%`) |
| **Propagates (official)** | `707 / 718` \| `55 / 718` | **`711 / 718` \| `71 / 718`** | Arabian `+16` (`+29.1%`); `cond1=396`, `cond2=73` |
| **No Teleport (`far_frac < 0.05`)** | `718 / 718` \| `718 / 718` | `718 / 718` \| `718 / 718` | Unchanged (`100%`) |
| **Stable (`max_z <= 5.0`)** | **`714 / 718` \| `701 / 718`** | `700 / 718` \| `699 / 718` | Bay stability `-14` windows |
| **Physical Validity** | `718 / 718` \| `718 / 718` | `718 / 718` \| `718 / 718` | `0` invalid windows |
| **Passed All** | **`703 / 718`** \| `55 / 718` | `696 / 718` \| **`70 / 718`** | Bay `-7`, Arabian `+15` |
| **Mean Causality (/15)** | `13.1851` | **`13.1955`** | `+0.0104` |
| **Zero-Shock Identity** | `718 / 718` (`0.0`) | `718 / 718` (`0.0`) | Exact `max_abs_diff = 0.0` |

---

## 5. Updated Multi-Candidate Comparison (`2018–2019` Val, `n = 718`)

| Candidate | Forecast Pts | Mean Skill | Day-8 `t2m` Skill | Day-1 / Day-8 CSI | Day-8 `tp` VR | Bay Prop (All) | Arabian Prop (All) | Causality (/15) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **H0 Baseline** | `0.0000` | `-0.002858` | `-0.2240` | `0.5018 / 0.2875` | `0.4245` | `690` (`690`) | **`111`** (`111`) | `13.326` |
| **C1** | `7.5641` | `+0.030256` | `-0.1705` | **`0.5232`** / `0.2908` | **`0.5195`** | `712` (`712`) | `104` (`104`) | **`13.339`** |
| **C2** | `8.9187` | `+0.035675` | **`-0.0751`** | `0.5075 / 0.3043` | `0.5099` | `713` (`707`) | `34` (`33`) | `13.120` |
| **C3-A (Active H1)** | `9.6354` | `+0.037973` | `-0.1323` | `0.5214 /` **`0.3073`** | `0.4992` | `707` (`703`) | `55` (`55`) | `13.185` |
| **C3-B** | `8.5957` | `+0.034383` | `-0.1348` | `0.5201 / 0.2958` | `0.5154` | **`716` (`716`)** | `54` (`53`) | `13.216` |
| **C5-A (`c5a_retry`)** | **`9.7469`** | **`+0.038988`** | `-0.1143` | `0.5217 / 0.3030` | `0.4831` | `711` (`696`) | `71` (`70`) | `13.196` |

---

## 6. Statistical & Metric Audit Addendum (Issues 1–3)

### Issue 1 — Aggregate Metric Reconciliation
Per [official_ref.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/evaluation/official_ref.py#L80-L88) and [benchmark.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/evaluation/benchmark.py#L116-L125), `forecast_points` averages per-window `skill_vs_best` and `csi_skill_vs_best` across `REQUIRED_LEADS = (1, 4, 8)`:
- `rmse_pts = 30.0 * clip(mean_ss / 0.12, 0, 1)`
- `csi_pts = 15.0 * clip(mean_csi_skill / 0.10, 0, 1)`
- `points = rmse_pts + csi_pts`
- **C3-A:** `mean_ss = +0.037973 → rmse_pts = 9.4932`; `mean_csi_skill = +0.000948 → csi_pts = 0.1422`; `points = 9.6354`.
- **C5-A:** `mean_ss = +0.038988 → rmse_pts = 9.7469`; `mean_csi_skill = -0.003823 → csi_pts = 0.0000` (clipped at `0` by `np.clip(..., 0, 1)`); `points = 9.7469`.
- **Conclusion:** There is no labelling or calculation bug; `csi_pts = 0.0000` reflects the official `0`-floor on a slightly negative per-window `mean_csi_skill` (`-0.003823`), not zero CSI.

### Issue 2 — Paired 14-Day Moving-Block Bootstrap 95% CIs (`n_boot = 500`, Identical Blocks)
| Metric (`C5-A − C3-A`) | Observed Paired Δ | 95% Paired Block CI | Distinguishable from `0`? |
| --- | ---: | --- | --- |
| **Forecast points** | `+0.1115` | `[-0.8707, +0.5808]` | **No** (crosses `0`) |
| **`rmse_pts`** | `+0.2537` | `[-0.1098, +0.6751]` | **No** (crosses `0`) |
| **`mean_csi_skill`** | `-0.004771` | `[-0.008020, -0.001708]` | **Yes** (regression) |
| **Day-8 `t2m` skill** | `+0.0180` | `[+0.0109, +0.0264]` | **Yes** (improvement) |
| **Day-10 `t2m` skill** | `+0.0210` | `[+0.0120, +0.0311]` | **Yes** (improvement) |
| **Day-1 / Day-4 / Day-8 / Day-10 CSI** | `+0.0002 / -0.0013 / -0.0043 / -0.0039` | `[-0.0025,+0.0026] / [-0.0061,+0.0030] / [-0.0090,+0.0006] / [-0.0081,+0.0006]` | **No** (all cross `0`) |
| **Arabian `propagates` rate** | `+0.0223` (`+16/718`) | `[+0.0028, +0.0460]` | **Yes** (improvement) |
| **Bay `stable` rate** | `-0.0195` (`-14/718`) | `[-0.0376, -0.0056]` | **Yes** (regression) |
| **Bay `passed_all` rate** | `-0.0097` (`-7/718`) | `[-0.0251, +0.0028]` | **No** (crosses `0`) |

### Issue 3 — Arabian & Bay Propagation vs. Stability Intersections (`n = 718`)
- **Arabian Sea (`monsoon_stall`):** `both = 45`, `gained = 26`, `lost = 10` (`55 → 71`). All **`26/26` (`100%`)** newly propagating windows in C5-A are **stable** (`max_z` mean `2.028`, max `3.814`, well below `5.0`). Across all 718 windows: `cond1 & cond2 = 71`, `prop & stable = 70`, `prop & ~stable = 1`.
- **Bay of Bengal (`warm_ocean`):** C5-A `lost_stable = 14`, `gained_stable = 0` (`714 → 700`), with `max_z` in those 14 windows ranging from `5.124` to `7.188` (`> 5.0`), reducing `passed_all` from `703` to `696`.

**Audit Conclusion:** The `+0.1115` `forecast_points` difference is **not** statistically distinguishable from validation-window variation (`[-0.8707, +0.5808]`), while `mean_csi_skill` (`-0.0048`) and Bay stability (`-14/718`) show small but statistically significant regressions alongside statistically significant gains in Day-8/10 `t2m` skill (`+0.018 / +0.021`) and Arabian Sea propagation (`+16/718`, 100% stable in newly gained windows). Retaining **C3-A** as the active H1 baseline remains the most conservative, evidence-based decision.

