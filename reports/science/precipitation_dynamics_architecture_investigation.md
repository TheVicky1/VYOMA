# Joint Precipitation Dynamics & Multi-Scale Architecture Investigation

## A. Executive Summary
This read-only investigation connects the precipitation (`tp`) anomalies observed in **C5-A** (`35d2a35c...`, `t2m` weight `1.10`) with a structural and empirical receptive-field audit of **MonsoonResCNN** (`C3-A`, `50295697...`).

**Key Verified Findings:**
1. **Bay of Bengal (`14` stability regressions):** `tcwv` perturbation peaks **first** (mean lead `2.57`), followed by `tp` (`3.21`), `u10` (`3.86`), `msl` (`4.71`), `v10` (`5.79`), and `t2m` (`6.57`). Spatial correlation between `|Δtp|` and `|Δtcwv|` is `0.696` at Day 1 (`0.587` Day 4), with `86.0%` of `tp` energy inside the Bay box at Day 1 (`97.5%` inside near mask). Thus, Bay instability is **not** late-horizon `t2m` drift; it is **early-lead convective `tcwv → tp` amplification** within the `warm_ocean` region.
2. **Arabian Sea (`26` gained vs. `10` lost):** In Group A (`26`), onset windows (`non_JJAS`, `n=5`) have low Day-8 energy (`11.35`) while active `JJAS` windows (`n=21`) have `110.03`. In both Group A and Group D (`10`), Day-4 `|Δtp|` correlates with `|Δtcwv|` (`0.539` / `0.537`) and `|Δwspd|` (`0.438` / `0.412`), but in peak-monsoon high-wind Group D (`8.79 m/s`), C5-A's faster `u10` damping drops `late_out` below `cond2`.
3. **Measured Effective Receptive Field (ERF):** Although `MonsoonResCNN` (`10` sequential `3×3` convs, `179,286` params) has a theoretical RF of `21×21` (radius `10` cells), **50% of its actual Day-1 `tp` Jacobian sensitivity lies within radius `3` cells** (`63.8%` C3-A, `60.4%` C5-A) and **90% within `5–6` cells** (`mean radius 3.19` C3-A, `3.37` C5-A). This `~330–550 km` effective range limits synoptic-scale (`1,000–2,000 km`) wind–moisture–temperature transport.
4. **Recommended Architecture:** **Option 2 (`MultiScaleBranchResCNN`)** — parallel `3×3` (`d=1`) and `3×3` (`d=3`) branches inside each residual block (`179,286` params, `+0.0%` overhead, `RF 37×37`, `28.34 ms` 10-step CPU).

---

## B. Existing Precipitation-Dynamics Findings
- C5-A's sole training change (`t2m` weight `1.00 → 1.10`) improved Day-8/10 `t2m` skill (`+0.0180 / +0.0210`) and Arabian propagation (`55 → 71/718`), while reducing `mean_csi_skill` (`+0.000948 → -0.003823`), smoothing Day-8 `tp` variance (`0.4992 → 0.4831`), and causing `14` Bay `tp` stability spikes (`max_z 5.124–7.188`).
- Full coupling metrics are recorded in [precipitation_coupling_analysis.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/precipitation_coupling_analysis.json).

---

## C. Bay of Bengal Instability Analysis (`14` Windows)
1. **Lead-lag sequence:** Mean peak `z` lead: `tcwv (2.57) → tp (3.21) → u10 (3.86) → msl (4.71) → v10 (5.79) → t2m (6.57)`. Water vapour (`+15%` initial shock) triggers `tp` spikes **before** wind divergence peaks.
2. **Spatial correlations with `|Δtp|`:** Strongest with `|Δtcwv|` (`0.696` Day 1 → `0.587` Day 4 → `0.556` Day 8), followed by `|Δt2m|` (`0.641 → 0.505 → 0.444`) and `|Δwspd|` (`0.627 → 0.563 → 0.482`).
3. **Localization:** `86.0%` of `tp` energy is inside the Bay box at Day 1 (`97.5%` inside near mask), spreading to `49.4%` inside box (`86.3%` near mask) at Day 8. The spikes are **localized convective responses** in the alternate branch, not prime-branch instability.

---

## D. Arabian Sea Propagation Analysis (`26` Gained vs. `10` Lost)
- **Group A (`26`):** `5` onset (`non_JJAS`, Day-8 energy `11.35`) and `21` active (`JJAS`, Day-8 energy `110.03`). Day-4 spatial correlations: `corr(|Δtp|, |Δtcwv|) = 0.5393`, `corr(|Δtp|, |Δwspd|) = 0.4379`. Lower Day-1 peak (`228.9 → 207.7`) + higher Day-8 `tp` energy (`32.3 → 45.5`) enabled all `26/26` to clear `cond2`.
- **Group D (`10`):** All `10` are peak `JJAS` high-wind cases (`mean wspd 8.79 m/s` vs `7.36 m/s` in Group A). Despite similar Day-4 correlations (`0.5367` `tp–tcwv`, `0.4116` `tp–wspd`), C5-A's faster wind-energy decay in strong-wind regimes drops `late_out` (`6.76 → 5.12`) below `cond2` in `9/10` windows.

---

## E. Shared Monsoon-Onset Windows (`137`, `139`, `156`)
Windows `137` (`2018-05-20`), `139` (`2018-05-22`), and `156` (`2018-06-08`) appear in **both** Group A and Group B. They represent moist pre-monsoon/onset transitions (`Bay tcwv ~59.8 kg/m²`) where heightened convective `tp` sensitivity simultaneously pushes Arabian `monsoon_stall` over `cond2` and pushes Bay `warm_ocean` `tp` spikes past `max_z = 5.0`.

---

## F. Current Architecture Audit (`MonsoonResCNN`)
From [models/transition.py](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/models/transition.py):
- **Computational graph:** `cat([hist_flat (18), static (2), phase (2)])` (`22` ch) → `stem` (`Conv2d(22→48, k=3, p=1, replicate)` + `ChannelLayerNorm` + `GELU`) → `4 × ResidualBlock` (each: `Conv(48→48, k=3, p=1) → CLN → GELU → Conv(48→48, k=3, p=1) → CLN → (+res) → GELU`) → `head` (`Conv(48→6, k=3, p=1)`) → `history[:, -1] + delta_norm`.
- **Exact counts:** `10` Conv2d layers (`k=3, s=1, d=1, p=1, replicate`), `179,286` parameters, `23.23 ms` 10-step CPU latency (untrained prototype benchmark).

---

## G. Receptive-Field Analysis (Theoretical vs. Measured ERF)
- **Theoretical RF:** `1 + 10 × 2 = 21 × 21` (radius `10` cells).
- **Measured ERF (`tp(16, 18)` Jacobian on `sample_initial_state.json`):**
  - `cheb_le_0`: `9.1%` (C3-A) / `8.5%` (C5-A)
  - `cheb_le_3`: **`63.8%`** (C3-A) / **`60.4%`** (C5-A) → **50% ERF radius = 3 cells**
  - `cheb_le_5`: **`90.4%`** (C3-A) / `87.9%` (C5-A) → **90% ERF radius = 5–6 cells**
  - `cheb_le_10`: `100.0%` (mean Euclidean radius: `3.19` C3-A, `3.37` C5-A).

---

## H. Architectural Alternative Comparison

Recorded in [architecture_comparison.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/architecture_comparison.json) (all prototypes measured untrained on CPU, `10`-step rollout):

| Option | Params (`Δ%`) | Theoretical RF | CPU 10-Step Mean | Spatial Context & Risks | Rank |
| --- | ---: | --- | ---: | --- | --- |
| **0. `MonsoonResCNN` (Baseline)** | `179,286` (`0%`) | `21×21` (`r=10`) | `23.23 ms` | Local (`ERF r=3–5`); misses synoptic `t2m`/moisture transport | — |
| **1. `DilatedResCNN (1,2,2,1)`** | `179,286` (`0%`) | `29×29` (`r=14`) | `23.22 ms` | Broader RF, **risk of checkerboard/gridding artifacts** on `tp` | 3 |
| **2. `MultiScaleBranchResCNN (d=1 & d=3)`** | **`179,286` (`0%`)** | **`37×37` (`r=18`)** | **`28.34 ms`** | **Best balance:** `d=1` preserves local `tp` detail; `d=3` captures synoptic `~2000 km` coupling without gridding or upsampling artifacts | **1** |
| **3. `LightweightUNet (2-level)`** | `91,590` (`-49%`) | Global (`~42×42`) | `11.31 ms` | Bilinear upsampling & pooling risk smoothing `tp` variance further (`<0.40`) | 4 |
| **4. `GlobalContext-Gated ResCNN`** | `184,134` (`+2.7%`) | Global pool | `27.29 ms` | Domain-mean gating lacks directional/regional spatial structure | 2 |
| **5. Preserve Architecture (Loss/Train only)** | `179,286` (`0%`) | `21×21` (`r=10`) | `23.23 ms` | Exhausted diminishing returns in C2/C3-B/C5-A (`t2m` skill stuck `< -0.11`) | 5 |

---

## I. Combined Scientific Interpretation & J. Recommended Next Experiment
1. **Why local dynamics + `t2m` loss reweighting hit a wall:** Because `MonsoonResCNN`'s ERF is concentrated within `r = 3–5` cells, long-range `t2m` advection (`-0.1323` Day-8 skill) cannot be fixed by `t2m` loss weighting alone; pushing `t2m` weight (`1.10`) instead over-sensitizes local `tcwv → tp` convective coupling, causing early-lead Bay `tp` spikes (`Group B`).
2. **Why `MultiScaleBranchResCNN` is the right single-factor test:** Keeping exact parameter count (`179,286`), exact C3-A loss/curriculum, and a dedicated local `d=1` branch alongside a `d=3` regional branch isolates **multi-scale spatial context** without adding capacity bloat or loss-weight confounding. Full plan in [proposed_architecture_experiment.md](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/proposed_architecture_experiment.md).

---

## K. Direct Answers to Final Questions & Limitations
1. **Cause of abnormal C5-A `tp` response:** Heightened local `tcwv → tp` convective sensitivity (`tp` spikes `5.12–7.19 std` at Days 1–3) induced indirectly by `t2m` loss weighting (`1.10`).
2. **Relationship (`tp, tcwv, u10, v10`):** In Bay `warm_ocean`, `tcwv` peaks first (`lead 2.57`), `tp` follows (`3.21`, `r=0.696` with `tcwv`), then `u10/v10` (`3.86/5.79`).
3. **Is existing architecture sufficient?** Only for short-range (`1–4` day) local dynamics; its `r=3–5` ERF limits synoptic `t2m` and regional moisture transport.
4. **Is insufficient spatial context plausible?** **Yes** — directly supported by `ERF 50% = 3 cells` and negative Day-8/10 `t2m` skill across all `MonsoonResCNN` loss variants.
5. **Most appropriate alternative:** **Option 2 (`MultiScaleBranchResCNN`, parallel `d=1` + `d=3`)**.
6. **Could it improve Arabian without worsening Bay?** Plausible **hypothesis** (wider `d=3` branch distributes energy spatially rather than trapping convective spikes in `r=3`), but **not yet established** until trained and evaluated.
7. **Next focus:** **Multi-scale architecture** (with C3-A's exact loss/curriculum held fixed).
8. **Smallest informative experiment:** Single-factor `MultiScaleBranchResCNN` (`179,286` params) on C3-A's exact `6→4→4→8→8` recipe.
- **Limitations:** Correlation/lead-lag in `Group B`/`A` does not prove physical causality; ERF is measured on `sample_initial_state.json`; prototype latencies are untrained CPU benchmarks.

