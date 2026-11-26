# V4-D: Arabian Sea Shock Propagation & Autoregressive Dynamics Diagnosis

## 1. Executive Summary

This report presents a strictly read-only scientific diagnosis of why the official Arabian Sea `monsoon_stall` intervention (`u10, v10 × 0.6` in `8°N–20°N, 65°E–75°E`) exhibits lower official `propagates` pass rates in newer Monsoon Twin candidates (**H1**: `111/718`, **C1**: `104/718`, **C2**: `34/718`, **C3-A**: `55/718`, **C3-B**: `54/718`) despite improved forecast skill (`0.0 → 7.56 → 8.92 → 9.64` points).

**Key Findings (all 718 validation windows, `2018–2019`; `2020–2021` test sealed):**
1. **No teleportation, no instability, no physical invalidity:** Across all 5 candidates, `localized` passes `718/718`, `no_teleport` passes `718/718` (`far_frac_max < 0.05`), `physical_valid` passes `718/718`, and `zero_shock` equality is exact (`max_abs_diff = 0.0`).
2. **Exact mathematical cause of `propagates` failures:** Official `propagates` requires both `late_out > 1.5 * out_day1` (`cond1`) and `late_out > 0.02 * max_total_energy` (`cond2`). While `cond1` passes in `296–559/718` windows, **`cond2` is the bottleneck** (`111` H1, `106` C1, `34` C2, `56` C3-A, `56` C3-B). Arabian Sea difference energy peaks at Day 1 (`100.5–114.5`) from the initial wind step and decays monotonically (`22.4–27.8` at Day 10 in C1–C3B), with `89.2–94.5%` of energy remaining inside the near-region mask at Days 8–10.
3. **Strong seasonal and wind-regime dependence:** Arabian Sea propagation is almost exclusively a **JJAS / SW monsoon / high-wind** phenomenon (`SW_monsoon`, `n=204`: `50.0%` H1, `46.1%` C1, `24.0%` C3-A, `26.0%` C3-B, `15.2%` C2; `NE_winter`, `n=263`: `0.0%` across all 5 candidates; `non_JJAS`, `n=474`: `0.0–0.8%`).
4. **Smooth trajectory convergence, not abrupt collapse:** `u10` and `v10` perturbations decay smoothly (`u10` remaining fraction in C1: `0.934` Day 1 → `0.382` Day 4 → `0.167` Day 8) while preserving direction (`cosine_sim: 0.958 → 0.731 → 0.505`). C2 converges fastest toward the prime trajectory (`u10_rem: 0.898 → 0.336 → 0.157`).
5. **Coherent but weak multi-channel coupling:** As wind perturbations decay, `msl`, `tcwv`, `tp`, and `t2m` normalized differences **grow** from Day 1 to Day 8–10, but remain small (`0.005–0.024 std` domain-wide) and largely confined near the Arabian Sea.
6. **Contrast with Bay of Bengal (`warm_ocean`):** Bay total energy starts lower (`43.6–46.4` at Day 1) and **grows** into Days 2–4 (`62.5–76.2`), with `13–20%` of energy spreading outside the near mask by Day 8, easily satisfying `cond2` (`707–716/718` in C1–C3B).

---

## 2. Exact Experiment Methodology & Provenance

- **Script:** [investigate_v4d.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/scripts/science/investigate_v4d.py)
- **Dataset & Split:** `val` partition (`2018–2019`, `718` consecutive `3-day history + 10-day rollout` windows). `2020–2021` test partition was **not** accessed.
- **Standardization:** `stats.json` (`std = [13.4636, 7.5533, 2.8990, 2.4270, 619.02, 20.4944]`).
- **Official Helpers:** `evaluation/official_ref.py` (`sha256: 0000...` — recorded in [v4d_sensitivity_by_lead.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/v4d_sensitivity_by_lead.json)).
- **Machine-Readable Outputs:**
  - [v4d_sensitivity_by_lead.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/v4d_sensitivity_by_lead.json) (`600` lead-channel records)
  - [v4d_seasonal_dynamics.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/v4d_seasonal_dynamics.json) (`160` subgroup records)

| Candidate | Checkpoint Path | SHA256 | Zero-Shock Max Abs Diff |
| --- | --- | --- | --- |
| **H1** | `checkpoints/model.pt` | `b27bcf19ee324ed5ba478bf7b929b65ed6579d920f21cea508f47e5c91c7fc9a` | `0.0` |
| **C1** | `checkpoints/candidates/c1/model.pt` | `2d0de7a9c20e0883b6eb1c9e25550c44e3900d8f7463dc38f3738272c140f61a` | `0.0` |
| **C2** | `checkpoints/candidates/c2/model.pt` | `f80c6357ecc4b351d2ee5ffc739f9c64dc24adad0b23eb6f468a302edf1da098` | `0.0` |
| **C3-A** | `checkpoints/candidates/c3/c3a/model.pt` | `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8` | `0.0` |
| **C3-B** | `checkpoints/candidates/c3/c3b/model.pt` | `48a8ec82c229e06dd768a9e80436cb503fde21fdd3d774fa45b72391ebcb4d5d` | `0.0` |

---

## 3. Lead-Wise Arabian Intervention Results & Failure Decomposition

### Failure Decomposition (`n = 718`)
| Candidate | `localized` | `no_teleport` | `cond1` (`out > 1.5×d1`) | `cond2` (`late_out > 2% peak`) | `propagates` | `stable` | `phys_valid` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **H1** | `718` | `718` | `559` | `111` | `111` | `714` | `718` |
| **C1** | `718` | `718` | `469` | `106` | `104` | `704` | `718` |
| **C2** | `718` | `718` | `296` | `34` | `34` | `694` | `718` |
| **C3-A** | `718` | `718` | `357` | `56` | `55` | `701` | `718` |
| **C3-B** | `718` | `718` | `342` | `56` | `54` | `701` | `718` |

### Total Difference Energy & Near-Mask Fraction (`arabian_stall`)
| Candidate | Day 1 (`near%`) | Day 2 (`near%`) | Day 4 (`near%`) | Day 8 (`near%`) | Day 10 (`near%`) | Far Energy (all leads) |
| --- | --- | --- | --- | --- | --- | --- |
| **H1** | `100.47` (`99.8%`) | `75.66` (`99.3%`) | `53.78` (`97.8%`) | `59.00` (`96.1%`) | `59.20` (`95.1%`) | `0.000` |
| **C1** | `104.54` (`99.7%`) | `81.78` (`99.3%`) | `44.46` (`97.6%`) | `31.74` (`92.8%`) | `27.09` (`89.2%`) | `0.000` |
| **C2** | `103.59` (`99.6%`) | `73.46` (`99.2%`) | `34.13` (`97.9%`) | `24.81` (`94.5%`) | `22.39` (`91.8%`) | `0.000` |
| **C3-A** | `114.52` (`99.7%`) | `91.56` (`99.4%`) | `49.60` (`98.0%`) | `31.94` (`94.0%`) | `27.75` (`90.2%`) | `0.000` |
| **C3-B** | `110.08` (`99.6%`) | `86.19` (`99.3%`) | `42.19` (`97.7%`) | `26.60` (`93.4%`) | `22.51` (`91.2%`) | `0.000` |

**Diagnosis:** The signal does **not** fail because of teleportation or instability. In **C1–C3B**, the initial Day-1 energy (`103.6–114.5`) decays steadily while `93–98%` stays within the near mask through Day 8, leaving outside-near energy at Days 4–8 below the `2%` of Day-1 peak threshold (`~2.1–2.3` energy units) in most windows. In **H1**, total energy rebounds slightly after Day 4 (`53.78 → 59.00`), keeping more windows above `cond2`.

---

## 4. Wind Dynamics Investigation (`u10` and `v10`)

Inside the Arabian Sea box (`120` cells):
- **Day 1:** `u10` retains `89.8%` (C2) to `98.7%` (H1) of the initial perturbation (`v10`: `74.3%` C2 to `80.0%` C3-A); cosine similarity is `0.955–0.966` with `0.0%` sign reversal.
- **Day 2:** `u10` drops to `58.8%` (C2), `64.3%` (C3-A), `64.8%` (C1), `68.0%` (C3-B), `69.7%` (H1); `v10` drops to `43.3–51.6%`. Sign reversal remains `0.0%`.
- **Day 4:** `u10` drops to `33.6%` (C2) – `44.1%` (H1); `v10` drops to `26.2%` (C2) – `37.5%` (H1); cosine similarity `0.698–0.776`; sign reversal `0.8–1.8%`.
- **Day 8:** `u10` reaches `15.7%` (C2), `16.7%` (C1), `17.9%` (C3-A), `17.1%` (C3-B), `25.9%` (H1); `v10` reaches `13.5%` (C2) – `18.9%` (C1); cosine similarity `0.470–0.513`; sign reversal `3.9–6.4%`.

**Conclusion:** The wind response decays **smoothly** toward the prime trajectory while preserving its initial direction (`cos > 0.5` through Day 8), with `v10` damping slightly faster than `u10` on Days 1–4.

---

## 5. Seasonal & Atmospheric-Regime Dependence

| Subgroup | `n` | H1 | C1 | C2 | C3-A | C3-B |
| --- | --- | --- | --- | --- | --- | --- |
| **JJAS** | `244` | `43.9%` (`107`) | `41.0%` (`100`) | `13.9%` (`34`) | `22.1%` (`54`) | `22.1%` (`54`) |
| **non-JJAS** | `474` | `0.8%` (`4`) | `0.8%` (`4`) | `0.0%` (`0`) | `0.2%` (`1`) | `0.0%` (`0`) |
| **2018** | `363` | `21.5%` (`78`) | `11.3%` (`41`) | `4.1%` (`15`) | `6.3%` (`23`) | `6.3%` (`23`) |
| **2019** | `355` | `9.3%` (`33`) | `17.7%` (`63`) | `5.4%` (`19`) | `9.0%` (`32`) | `8.7%` (`31`) |
| **SW Monsoon (`u>0, v>0`)** | `204` | `50.0%` (`102`) | `46.1%` (`94`) | `15.2%` (`31`) | `24.0%` (`49`) | `26.0%` (`53`) |
| **NE Winter (`u<0, v<0`)** | `263` | `0.0%` (`0`) | `0.0%` (`0`) | `0.0%` (`0`) | `0.0%` (`0`) | `0.0%` (`0`) |
| **Transitional** | `251` | `3.6%` (`9`) | `4.0%` (`10`) | `1.2%` (`3`) | `2.4%` (`6`) | `0.4%` (`1`) |
| **High Wind Tertile** | `239` | `43.5%` (`104`) | `40.2%` (`96`) | `13.4%` (`32`) | `20.5%` (`49`) | `22.2%` (`53`) |
| **Low Wind Tertile** | `240` | `1.2%` (`3`) | `0.8%` (`2`) | `0.0%` (`0`) | `0.4%` (`1`) | `0.0%` (`0`) |
| **High `tcwv` Tertile** | `239` | `35.1%` (`84`) | `36.4%` (`87`) | `11.3%` (`27`) | `20.1%` (`48`) | `19.2%` (`46`) |
| **Low `msl` Tertile** | `240` | `37.9%` (`91`) | `36.2%` (`87`) | `8.8%` (`21`) | `15.8%` (`38`) | `17.5%` (`42`) |

Arabian Sea propagation occurs almost exclusively during **JJAS / SW monsoon / high-wind / high-moisture / low-pressure** conditions. In `NE_winter` (`n=263`), pass rate is `0.0%` for all 5 models.

---

## 6. Channel Coupling & Prime/Intervention Convergence

For **C1** (`mean_norm_diff` Day 1 → Day 4 → Day 8 → Day 10, `arabian_stall`):
- **`u10`:** `0.0619 → 0.0388 → 0.0259 → 0.0226` (`0.179 → 0.075 m/s` at d1→d8)
- **`v10`:** `0.0457 → 0.0302 → 0.0254 → 0.0246` (`0.111 → 0.062 m/s`)
- **`msl`:** `0.0080 → 0.0107 → 0.0111 → 0.0117` (`4.95 → 6.85 Pa`)
- **`tcwv`:** `0.0068 → 0.0104 → 0.0141 → 0.0139` (`0.140 → 0.289 kg/m²`)
- **`tp`:** `0.0127 → 0.0143 → 0.0239 → 0.0241` (`0.096 → 0.181 mm/day`)
- **`t2m`:** `0.0023 → 0.0040 → 0.0053 → 0.0060` (`0.030 → 0.072 K`)

The wind perturbation **does** induce growing `msl`, `tcwv`, `tp`, and `t2m` responses through Day 8–10, so the branches do **not** converge identically in thermodynamic channels. However, the secondary thermodynamic energy is small compared to the initial Day-1 wind energy (`104.5`), so total energy still declines monotonically as `u10/v10` converge toward the prime trajectory. **C2** shows the fastest convergence across all six channels (`d8` `tp=0.0200`, `tcwv=0.0121`, `u10=0.0231`, `v10=0.0216`).

---

## 7. Bay of Bengal vs. Arabian Sea Comparison

- **Bay (`warm_ocean`):** Energy starts at `43.6–46.4` (Day 1), **amplifies** to `65.6–76.2` (Day 4), and spreads outward (`near%` drops to `80.9–87.0%` at Day 8 in C1–C3B). All 4 V4-C candidates achieve `707–716/718` propagation.
- **Arabian (`monsoon_stall`):** Energy starts at `100.5–114.5` (Day 1) and **decays** to `24.8–31.9` (Day 8 in C1–C3B), with `92.8–94.5%` remaining inside the near mask.
- **Implication:** The drop in Arabian Sea `propagates` from C1 (`104`) to C3-A (`55`) and C2 (`34`) is **specific to wind-perturbation damping and outward advection**, not a general loss of thermodynamic sensitivity.

---

## 8. Hypothesis Assessment

| Hypothesis | Assessment | Evidence |
| --- | --- | --- |
| **H1 — Autoregressive sensitivity decay** | **Supported** | Wind perturbation decays smoothly (`u10_rem`: `~94% → 38% → 17%` d1→d4→d8) over autoregressive steps. |
| **H2 — Mean-state optimization** | **Supported** | Longer-horizon / late-step-weighted training (C2, C3-A) improves forecast points (`7.56 → 8.92 → 9.64`) while accelerating trajectory convergence and reducing Arabian `propagates` (`104 → 55 / 34`). |
| **H3 — Seasonal dependence** | **Supported** | `SW_monsoon` (`46.1%` C1, `24.0%` C3-A) vs. `NE_winter` (`0.0%` all models). |
| **H4 — Channel decoupling** | **Not supported** (partially weak) | `msl`, `tcwv`, `tp`, and `t2m` all grow monotonically in normalized difference from d1 to d8–d10, though absolute amplitudes remain small (`<0.025 std`). |
| **H5 — Spatial diffusion** | **Partially supported** | `90–94%` of energy stays inside the near mask at Day 8, while the remaining `6–10%` outside is slightly below `2%` of Day-1 peak energy (`cond2`). |
| **H6 — Training convergence** | **Supported** | C2 (`34/718`) and C3-A (`55/718`) converge faster in `u10/v10` than C1 (`104/718`) and H1 (`111/718`). |

---

## 9. Limitations & Final Research Decision

- **Limitations:** Analysis is restricted to the `2018–2019` validation partition (`718` windows); `2020–2021` test remains sealed. Correlations between wind decay and `msl/tcwv/tp` responses do not establish physical causality beyond model-learned dynamics.
- **Final Research Decision:** **Modify the scientific objective** (explicitly recognize the multi-step MSE vs. wind-perturbation persistence trade-off).
  - **Rationale:** V4-D demonstrates that **C3-A** is already physically valid (`718/718`), non-teleporting (`718/718`), exact on zero-shock (`0.0`), preserves Day-1 rainfall CSI (`0.5214` vs. C1 `0.5232`), preserves Bay propagation (`707/718`), and achieves the highest forecast skill (`9.6354` points, `+0.037973` mean skill). Its lower Arabian `propagates` count (`55/718` vs. C1 `104/718`) stems from `cond2` (`late_out > 2%` of Day-1 peak wind energy) combined with faster wind-perturbation damping under longer `h=8, 10` rollout MSE training — not from unphysical behavior.
  - **Optional Controlled Experiment (awaiting explicit approval if pursued):** If preserving C1-level Arabian wind-stall propagation alongside C3-A's forecast skill is desired, test a single-factor **short-horizon replay / early-step anchor** (`h=1` replay weight or `u10/v10` gradient-preservation check) against C3-A, with acceptance criteria `forecast_pts >= 9.3`, `day1_csi >= 0.520`, and `arabian_prop >= 90/718`.

