# V4-C2 Diagnosis & Controlled Experiment Plan

## 1. Frozen Baselines & Provenance
- **H1 Checkpoint:** [checkpoints/model.pt](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/checkpoints/model.pt) (`sha256: b27bcf19ee324ed5ba478bf7b929b65ed6579d920f21cea508f47e5c91c7fc9a`) — unchanged.
- **C1 Checkpoint:** [checkpoints/candidates/c1/model.pt](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/checkpoints/candidates/c1/model.pt) (`sha256: 2d0de7a9c20e0883b6eb1c9e25550c44e3900d8f7463dc38f3738272c140f61a`) — frozen.
- **C1 Reports:** [reports/science/c1_val_benchmark.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/c1_val_benchmark.json), [reports/science/c1_shock_benchmark.json](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/reports/science/c1_shock_benchmark.json).

---

## 2. Diagnosis of C1 Remaining Weaknesses (`2018–2019` Validation)
1. **Day-8 & Day-10 `t2m` Skill vs. Climatology:**
   - At Day 8, C1 beats Persistence on all 6 channels (`t2m` `+9.4%`, `tp` `+28.8%`, `u10/v10/msl/tcwv` `+25–29%`), **but trails 366-slot Train Climatology on `t2m` (`2.011 K` vs `1.718 K`, `ss_best = -0.1705`)** and slightly on `tp` (`-0.0101`) and `tcwv` (`-0.0106`).
   - *Root cause:* Uniform channel MSE (`1.0`) and uniform step averaging (`1/H`) give equal gradient weight to Day 1 and Day 10, while `CosineAnnealingLR` at `h=8` (`lr_scale=0.15`) and `h=10` (`lr_scale=0.10`) over only 4 epochs under-trains long-horizon `t2m`/`tcwv` trajectories.
2. **Arabian Sea Stall Propagation (`104/718` in C1 vs `111/718` in H1):**
   - C1 passes `nonzero` (`718/718`), `localized` (`718/718`, `0.9972`), and `no_teleport` (`718/718`, `1.98e-9`), and grows `out_energy` (`0.345 → 1.630`).
   - Failures occur when `out_energy_days_4_8` remains `< 2%` of total response energy in low-wind/winter regimes (`2018-01-01` sample: `0.0139 → 0.0481`, `> 1.5x` growth, but `< 0.02 * max_E`).
   - *Design constraint:* We will **not** optimize against shock thresholds; instead, stronger `h=8/10` multi-step training is expected to improve synoptic wind-moisture coupling naturally.

---

## 3. Controlled C2 Experiment Design ([configs/ml/c2.yaml](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/configs/ml/c2.yaml))
Keeping `MonsoonResCNN` (`179,286` params), `seed=42`, `batch_size=32`, `tp_var=0.05`, and `1→2→4→8→10` fixed, C2 introduces **two targeted, configurable changes**:
1. **Channel & Later-Lead Loss Weighting:**
   - `channel_weights: [1.3, 1.0, 1.0, 1.0, 1.0, 1.15]` (emphasizes `t2m` and `tcwv` where Day-8 skill vs. climatology lags).
   - `step_weighting: "linear"` (weights rollout step `k` proportionally to `k+1` so Days 4–10 receive stronger gradient signal).
2. **Long-Horizon Curriculum Budget:**
   - `h=8`: `6` epochs at `lr_scale: 0.25` (was `4` at `0.15`).
   - `h=10`: `6` epochs at `lr_scale: 0.15` (was `4` at `0.10`).
- **Expected Trade-offs:** Slightly longer GPU training (~6–7 min on RTX 4060 vs. ~5 min for C1); slight risk of trading ~0.5% Day-1 RMSE for stronger Day-4/Day-8 skill.
- **Outputs:** Isolated to `checkpoints/candidates/c2/` and `artifacts/candidates/c2/`.

