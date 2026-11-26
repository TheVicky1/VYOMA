# C5-A (`c5a_retry`) Forensic Scientific Investigation: Arabian Propagation Gains vs. Bay Stability Regression

## A. Executive Summary
**Verified Observations:** Comparing **C3-A** (`50295697...`) against **C5-A** (`35d2a35c...`, `t2m` weight `1.00 → 1.10`) across all `718` validation windows (`2018–2019`; `2020–2021` test sealed) reveals that **both** the Arabian Sea propagation gain (`55 → 71/718`) and the Bay of Bengal stability regression (`714 → 700/718`) are **driven by altered precipitation (`tp`) sensitivity**, not by `t2m` instability or longer `u10` wind persistence:
1. **Group B (`14` Bay stability regressions):** In **14/14 (`100%`)** of the windows where C3-A was stable (`max_z <= 5.0`) and C5-A exceeded `5.0` (`5.124–7.188`), the dominant channel crossing `5.0` is **`tp`** (precipitation), NOT `t2m`. Eleven of 14 (`78.6%`) cross `5.0` within **Days 1–3** (`first_lead` 1–3), driven by a `+54.4%` surge in Day-4 Bay `tp` difference energy (`151.58 → 234.02`) and `+50–56%` surges in `u10`/`v10` coupling.
2. **Group A (`26` newly propagating Arabian Sea windows):** C5-A does **not** retain `u10` wind perturbations longer (`u10` Day-8 energy drops `26.20 → 17.99`). Instead, Day-1 peak energy drops (`228.92 → 207.66`, lowering the `cond2` `2%` threshold) while Day-8 `tp` energy rises (`32.28 → 45.51`, `+41.0%`), lifting `late_out` (`3.6155 → 4.9636`) so all `26/26` pass `cond2` while remaining `100%` stable (`max_z` mean `2.028`, max `3.814`).
3. **Group D (`10` lost Arabian Sea windows):** All `10/10` are `JJAS` high-wind windows (`mean wspd 8.785 m/s` vs `7.355 m/s` in Group A) where C5-A's Day-8 energy decays faster (`107.54 → 79.04`) and `9/10` fail `cond2`.
4. **C5-B Recommendation:** **Revise the C5-B plan (`t2m` weight `1.05`) before launching.** Because C5-A's `forecast_points` gain (`+0.1115`, CI `[-0.8707, +0.5808]`) is not statistically distinguishable from zero, `mean_csi_skill` regressed significantly (`-0.004771`, CI `[-0.00802, -0.00171]`), and even `1.10` `t2m` weight triggered `14` early-lead `tp` stability spikes in the Bay, halving `1.10 → 1.05` is weakly powered and does not address the `tp`/`t2m` convective coupling mechanism.

---

## B. Arabian Sea — 26 New Propagation Cases (Group A)
- **Composition:** `21/26` `JJAS`, `5/26` `non_JJAS` (early May onset: e.g. `2018-05-13`, `2018-05-16`, `2018-05-20`, `2018-05-22`); `18` in `2018`, `8` in `2019`; `23/26` `SW_monsoon`, `3/26` `transitional`, `0/26` `NE_winter`; mean initial Arabian wind speed `7.3553 m/s`.
- **Exact `cond1` / `cond2` Mechanism:** In C3-A, `24/26` already passed `cond1` (`late_out > 1.5 * out_day1`) and **`0/26` passed `cond2`** (`late_out > 0.02 * peak`). In C5-A, **`26/26` pass both `cond1` and `cond2`**:
  - Day-1 total energy decreased (`228.92 → 207.66`, lowering the `2%` peak threshold from `~4.58` to `~4.15`).
  - `late_out` (Days 4–8 outside-near energy) increased `+37.3%` (`3.6155 → 4.9636`).
  - Day-8 channel energy shifted from `u10` (`26.20 → 17.99`) into **`tp` (`32.28 → 45.51`)**, `v10` (`17.31 → 19.29`), `tcwv` (`4.82 → 5.41`), and `t2m` (`0.41 → 0.53`).
- **Stability & Validity:** All `26/26` are physically valid (`0` invalid) and stable (`max_z` mean `2.0281`, max `3.814`, vs C3-A mean `1.8657`).

---

## C. Bay of Bengal — 14 Stability Regressions (Group B)
- **Composition:** `9/14` `JJAS`, `5/14` `non_JJAS` (`2018-05-20`, `2018-05-22`, `2018-05-27`, `2018-05-28`, `2018-10-09`); `9` in `2018`, `5` in `2019`; high initial Bay moisture (`mean tcwv = 59.78 kg/m²`, `mean t2m = 301.43 K`).
- **Dominant Variable & Timing:**
  - **14/14 (`100%`)** of stability threshold crossings (`max_z > 5.0`) are on **`tp`** (precipitation).
  - **First unstable lead:** Day 1 (`2` windows: `145`, `279`), Day 2 (`6` windows: `144`, `155`, `156`, `529`, `618`, `619`), Day 3 (`3` windows: `154`, `159`, `522`), Day 4 (`1` window: `617`), Day 7 (`2` windows: `137`, `139`). Thus **`11/14` (`78.6%`)** fail within **Days 1–3** — this is **not** late-horizon `h=8–10` drift.
  - **Energy amplification at Day 4:** Bay `tp` energy surges `+54.4%` (`151.58 → 234.02`), `v10` `+56.2%` (`18.26 → 28.53`), `u10` `+50.0%` (`10.68 → 16.02`), while `t2m` (`4.79 → 5.21`) and `tcwv` (`20.10 → 21.72`) change modestly (`+8–9%`).
  - **All 14 remain physically valid** (`tp >= 0`, finite, bounded `t2m`), and all 14 were stable in C3-A (`max_z` mean `3.7730`, range `2.637–4.815`) vs. C5-A (`5.8507`, range `5.124–7.188`).

---

## D. Arabian Sea — 10 Lost Propagation Cases (Group D)
- **Composition:** `10/10` (`100%`) `JJAS` (`6` in `2018`, `4` in `2019`; `8` `SW_monsoon`, `2` `transitional`), with **higher initial wind speed** (`8.7854 m/s`) than Group A (`7.3553 m/s`).
- **Failure Mode:** `8/10` still pass `cond1`, but **`9/10` fail `cond2`** (only window `584` passes `cond2` while failing `cond1`). In these strong-monsoon windows, C5-A's Day-4 (`179.68 → 122.75`) and Day-8 (`107.54 → 79.04`) perturbation energy decays faster, dropping `late_out` (`6.7570 → 5.1237`) below `2%` of Day-1 peak (`~282.3`).

---

## E. Cross-Group Comparison & F. Variable-Level Analysis

| Feature | Group A (`26` Gained Arab) | Group B (`14` Lost Bay Stab) | Group D (`10` Lost Arab) |
| --- | ---: | ---: | ---: |
| **JJAS / non-JJAS** | `21 / 5` | `9 / 5` | `10 / 0` |
| **Mean Arab `wspd` (m/s)** | `7.3553` | `6.5733` | `8.7854` |
| **Mean Bay `tcwv` (kg/m²)** | `57.74` | `59.78` | `59.49` |
| **Day-1 Energy (C3-A → C5-A)** | `228.9 → 207.7` (`-9.3%`) | `129.7 → 196.2` (`+51.2%`) | `298.1 → 282.3` (`-5.3%`) |
| **Day-8 Energy (C3-A → C5-A)** | `83.4 → 91.1` (`+9.2%`) | `80.9 → 132.2` (`+63.4%`) | `107.5 → 79.0` (`-26.5%`) |

Three windows (`137`, `139`, `156` — May/June 2018 monsoon onset) appear in **both** Group A and Group B, directly linking C5-A's heightened convective `tp` sensitivity to both behaviors.

---

## G. Temporal & Spatial Analysis
- **Prime trajectory divergence:** In Group A, C3-A and C5-A prime trajectories already differ modestly at Day 1 (`tp` norm diff `0.0841`, `v10` `0.0661`, `u10` `0.0564`), growing to `0.06–0.08` across `u10/v10/msl/tcwv/tp` by Day 8.
- **Spatial behavior:** No teleportation (`far_frac_max = 0.0` in all 3 groups). Both Group A's `late_out` increase and Group B's `tp` spikes occur in the near/reachable-outside-near convective regions during onset/active monsoon transitions.

---

## H. Statistical Confidence & Limitations
- **Statistically Supported (Paired 14-day block bootstrap, `n_boot = 500`):** Day-8/10 `t2m` skill gains (`+0.0180` CI `[+0.0109,+0.0264]`; `+0.0210` CI `[+0.0120,+0.0311]`), `mean_csi_skill` regression (`-0.004771` CI `[-0.00802,-0.00171]`), Arabian propagation gain (`+0.0223` CI `[+0.0028,+0.0460]`), and Bay stability regression (`-0.0195` CI `[-0.0376,-0.0056]`).
- **Not Statistically Distinguishable from Zero:** `forecast_points` (`+0.1115`, CI `[-0.8707, +0.5808]`) and individual-lead CSI diffs.
- **Subgroup Limitation:** Groups A (`26`), B (`14`), and D (`10`) are small, overlapping daily windows (e.g., consecutive runs `144–145`, `154–156`, `617–619`) and are **descriptive forensic diagnostics**, not independent statistical tests.

---

## I. Scientific Interpretation
Increasing `t2m` loss weight from `1.00` to `1.10` nudged `MonsoonResCNN` toward sharper coupling between thermodynamic state (`t2m` / `tcwv`) and convective precipitation (`tp`) during moist onset/monsoon regimes. That same convective `tp` sensitivity:
- Helped moderate-wind onset Arabian cases (`Group A`) generate enough Day 4–8 `tp` outward energy to cross `cond2`,
- Reduced `tp` CSI skill slightly (`mean_csi_skill -0.0048`) and smoothed ordinary `tp` variance (`0.4992 → 0.4831`), and
- Triggered localized Day 1–3 `tp` spikes (`> 5.0 std`) under Bay `warm_ocean` (`+3 K, +15% tcwv`) in `14` high-moisture windows (`Group B`).

---

## J. Implications & Assessment of Proposed C5-B (`t2m` weight `1.05`)

1. **Is changing only `t2m` weight to `1.05` scientifically justified?** **Weakly / No.** With `t2m` weight `1.10` yielding only `+0.1115` `forecast_points` (statistically indistinguishable from zero) and `-0.0048` `mean_csi_skill`, a `1.05` step halfway back toward C3-A (`1.00`) is unlikely to resolve the `t2m` vs. `tp` trade-off cleanly.
2. **Findings supporting `1.05`:** `t2m` Day-8/10 skill improved monotonically with `1.10` (`+0.018 / +0.021`), so `1.05` might recover some Bay stability (`700 → ~707–714`) and `csi_pts`.
3. **Findings contradicting `1.05`:** Bay instability (`14/14` on `tp`, `11/14` at Days 1–3) is an indirect convective `tp` sensitivity effect, not a linear `t2m` magnitude effect; and `1.05` will likely shrink the `+0.018` `t2m` gain into noise.
4. **Does `t2m` loss weighting explain Bay instability?** Only indirectly — via altered `t2m ↔ tp` convective coupling in high-moisture onset/monsoon windows (`tcwv ~59.8 kg/m²`).
5. **Could Arabian propagation be retained at `1.05`?** Uncertain; the `+16` net gain (`26` gained, `10` lost) had a wide CI (`[+0.0028, +0.0460]`) and depended on `tp` energy crossing `cond2`.
6. **Alternative explanations / investigations first:** Because `MonsoonResCNN` has a local 4-block 3×3 receptive field (`~8` cells/day) and `t2m` still scores `-0.114` to `-0.132` at Day 8, **loss-reweighting alone is hitting diminishing returns**. Before launching `1.05`, it is more informative to retain **C3-A** as H1 baseline and test whether **architectural/multi-scale context** (or investigating why `t2m` drifts cold at Days 8–10 without hurting `tp` CSI) is the real bottleneck.
7. **Is C5-B (`1.05`) sufficiently informative?** **Low information value** compared to its ~17-minute GPU cost, since effect sizes at `1.05` will likely lie inside block-bootstrap noise.
8. **Hard regression guards for any future C5-B:** `forecast_points >= 9.635`, `mean_csi_skill >= 0.000`, `day8_tp_vr >= 0.490`, `bay_stable >= 712/718`, `bay_passed_all >= 703/718`, `arabian_prop >= 55/718`, `physical_valid == 718/718`, `zero_shock == 0.0`.

### Final Recommendation
**Revise the C5-B plan rather than running `t2m` weight `1.05` blindly.** Keep **C3-A** as the active H1 baseline, and before any new training run, decide whether to (a) accept C3-A for H1/H2-B and focus next on multi-scale/architectural capacity for long-horizon `t2m` & `tp`, or (b) only run C5-B (`1.05`) if you specifically want to confirm the `1.00 / 1.05 / 1.10` dose-response curve under the hard regression guards above.

