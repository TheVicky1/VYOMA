# Monsoon Twin — V3.5 Deep Scientific Investigation & Manual Verification

## 1. Investigation Manifest & Environment
- **Branch:** `feat/vicky-science` (baseline checkpoint & artifacts preserved untouched)
- **Checkpoint SHA256:** `b27bcf19ee324ed5ba478bf7b929b65ed6579d920f21cea508f47e5c91c7fc9a` ([checkpoints/model.pt](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/checkpoints/model.pt))
- **Dataset SHA256:** `f37bdbd0bd44e6fe951adf36c9a08620075f9d17de391b04c97d61f06797903b` (external `..\monsoon-data\v1.0.0\india_climate_train.nc`)
- **Environment:** Python `3.12.10`, PyTorch `2.15.0+cpu`, NumPy `2.5.5`, Windows 11
- **Reproducible Commands:**
  - `..\monsoon-venv\Scripts\python.exe -m pytest tests\science\test_investigation.py -v`
  - `..\monsoon-venv\Scripts\python.exe scripts\science\investigate_model.py`

---

## 2. Executive Summary & Decision Gate

**Decision Gate Recommendation: B (Fix identified engineering defects before V4), followed by C (extend rollout curriculum & rainfall variance treatment in a new experiment).**

The H1 `MonsoonResCNN` checkpoint (`179,286` parameters) is a genuine, fast (`31.6 ms` median for 10-step CPU rollout), deterministic learned model that beats Persistence on all 6 channels at Day 1 and Day 4 across 6 diverse historical cases. However, independent adversarial testing uncovered **2 confirmed engineering defects** (`F01`, `F02`) and **2 scientific weaknesses** (`F03`, `F04`) that must be addressed before V4 qualification.

---

## 3. Classified Findings

| ID | Classification | Summary | Location |
| --- | --- | --- | --- |
| **F01** | `CONFIRMED_DEFECT` | `float32(233.15) == 233.1499939 < 233.15` triggers `PhysicalStabilityError` when cold clamp activates | [transforms.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/inference/transforms.py#L119), [validation.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/inference/validation.py#L86) |
| **F02** | `CONFIRMED_DEFECT` | `artifacts/manifest.json` keys (`checkpoint_sha256`, `lat`, `lon`, `context_days`, `supported_horizon`) mismatch Harshita's `contracts/schemas/engine_metadata.json` (`model_hash`, `latitudes`, `longitudes`, `context_steps`, `max_steps`) | [manifest.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/artifacts/manifest.json) |
| **F03** | `SCIENTIFIC_WEAKNESS` | Precipitation spatial variance ratio drops to `0.21–0.35` at Days 2–8 (below `0.40` anti-blur threshold) | [losses.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/training/losses.py#L19-L31) |
| **F04** | `SCIENTIFIC_WEAKNESS` | Multi-day drift beyond Day 4 (`Day 8 t2m RMSE 2.01 K` vs Persistence `1.90 K`); H1 only trained up to `h=4` | [training.yaml](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/configs/ml/training.yaml#L8-L15) |
| **F05** | `POTENTIAL_RISK` | `validate_history` does not reject negative input `tp` (silently clipped in `normalize_dynamic_np`) | [validation.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/inference/validation.py#L53-L61) |
| **F06** | `POTENTIAL_RISK` | Edge `t2m` RMSE (`3.04 K` at Day 14) exceeds interior (`2.38 K`) due to replicate boundary padding | [transition.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/models/transition.py#L18-L60) |
| **F07** | `VERIFIED_CORRECT` | 2005–2017 train-only stats, exact `2π/365` phase, zero-shock equality, clean import closure, fast CPU latency | [engine.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/inference/engine.py) |
| **F08** | `NOT_YET_VERIFIED` | Official Bay/Arabian shock causality checks and full 2020–2021 test evaluation (reserved for V4) | `evaluation/` |

---

## 4. Mathematical & Adversarial Verification (`test_investigation.py`)
- `test_hand_computed_transforms_all_regimes`: **PASSED** (exact z-score + `log1p(tp)` round trips for `0`, `1e-5`, `0.01`, `10.0`, `250.0 mm/day`).
- `test_extreme_overflow_and_clipping_bounds`: **PASSED** (overflow-safe `expm1` clamping).
- `test_phase_advancement_exact_no_leap_adjustment`: **PASSED** (exact `2π/365` 365-day cycle and 14-step equivalence).
- `test_adversarial_engine_inputs_and_artifacts`: **FAILED (caught F01)** at step 8 of random adversarial rollout when `t2m` hit the `233.15 K` lower clamp (`233.14999389648438 < 233.15`).

---

## 5. Real-Data Manual Forecasting Results (6 Diverse Cases)
Selected deterministically from `2005–2017` (train) and `2018–2019` (val):
- `train_heavy_rain` (`2006-05-27..29`)
- `val_heavy_rain` (`2019-08-04..06`)
- `val_low_rain` (`2018-02-14..16`)
- `val_high_temp_grad` (`2019-12-15..17`)
- `val_high_moisture` (`2018-07-15..17`)
- `val_strong_wind` (`2019-08-05..07`)

### Mean Physical RMSE Across 6 Cases (Model / Persistence / Train Climatology)
| Lead | `t2m` (K) | `tp` (mm/day) | `u10` (m/s) | `v10` (m/s) | `msl` (Pa) | `tcwv` (kg/m²) |
| --- | --- | --- | --- | --- | --- | --- |
| **Day 1** | **1.01** / 1.17 / 1.61 | **5.61** / 7.86 / 8.84 | **0.84** / 1.05 / 1.66 | **0.70** / 1.15 / 1.62 | **147.4** / 203.3 / 335.7 | **2.37** / 2.98 / 4.75 |
| **Day 4** | **1.71** / 1.89 / 1.46 | **7.55** / 11.65 / 7.91 | **1.25** / 1.73 / 1.44 | **1.25** / 2.02 / 1.35 | **240.2** / 369.4 / 207.7 | **5.00** / 6.71 / 5.80 |
| **Day 8** | 2.01 / 1.90 / 1.70 | **6.11** / 11.45 / 6.33 | **1.36** / 2.10 / 1.24 | **1.39** / 2.12 / 1.20 | **272.9** / 413.0 / 241.9 | 7.10 / 7.38 / 6.37 |
| **Day 10** | 2.35 / 2.11 / 1.85 | **5.94** / 11.75 / 5.93 | **1.37** / 2.19 / 1.12 | **1.46** / 2.16 / 1.21 | **284.7** / 421.0 / 242.1 | 7.75 / 7.78 / 5.87 |
| **Day 14** | 2.46 / 2.31 / 1.69 | **5.42** / 11.03 / 5.37 | **1.51** / 2.21 / 1.32 | **1.25** / 2.19 / 0.94 | **335.3** / 509.6 / 271.6 | 8.83 / 7.91 / 6.15 |

### Spatial Variance Ratio (`var(pred) / var(truth)`)
- **Day 4:** `t2m=1.094`, `tp=0.210`, `u10=0.779`, `v10=0.960`, `msl=1.106`, `tcwv=0.871`
- **Day 8:** `t2m=1.135`, `tp=0.351`, `u10=0.874`, `v10=0.902`, `msl=1.131`, `tcwv=0.820`

---

## 6. Model Internals & CPU Performance (`v35_metrics.json`)
- **Parameters:** `179,286` (100% trainable); healthy non-vanishing gradients across all layers (`0.00083` to `0.3077`); residual delta-to-state norm ratio `0.2111`.
- **Isolated CPU Latency (10 runs each) & `tracemalloc` Peak:**
  - `load_engine`: `27.32 ms` (`1.71 MB`)
  - `h=1`: median `2.42 ms`, p95 `2.77 ms` (`0.35 MB`)
  - `h=4`: median `9.86 ms`, p95 `12.28 ms` (`0.52 MB`)
  - `h=10`: median `31.60 ms`, p95 `36.48 ms` (`1.00 MB`)
  - `h=14`: median `38.58 ms`, p95 `51.89 ms` (`1.31 MB`)

---

## 7. Generated Artifacts & Visualizations
- [reports/science/v35_findings.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/v35_findings.json)
- [reports/science/v35_manual_cases.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/v35_manual_cases.json)
- [reports/science/v35_metrics.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/v35_metrics.json)
- [scripts/science/investigate_model.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/scripts/science/investigate_model.py)
- [tests/science/test_investigation.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/tests/science/test_investigation.py)
- 25 offline figures in `reports/science/v35_figures/` (including [summary_rmse_by_lead.png](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/v35_figures/summary_rmse_by_lead.png) and Day 4/8 6-panel maps + wind vector plots for `val_heavy_rain`, `val_low_rain`, and `val_strong_wind`).

