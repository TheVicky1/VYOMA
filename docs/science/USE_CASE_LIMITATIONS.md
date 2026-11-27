# Use-Case Scientific Limitations & Domain Guardrails

**Active Production Model:** `MonsoonResCNN-1.0.0` (C3-A)  
**Checkpoint SHA-256:** `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`

These guardrails apply across all five Monsoon Twin use cases so neither the Model Evidence UI nor submission claims overstate physical fidelity.

---

## 1. Spatial Resolution (`1° × 1°` Grid Averages)
- The model operates on a `32 × 36` latitude/longitude grid (`6.5°N–37.5°N`, `65.5°E–100.5°E`) at `1°` resolution (~`111 km` per cell).
- Each cell represents a grid-box daily mean. Coastal grid cells blend land and ocean conditions.
- Outputs must **not** be interpreted as farm-plot, street-level, or district flood-depth forecasts.

## 2. Counterfactual Initial-Condition Scope
- `ClimateEngine.rollout()` applies `delta_physical` **once** to the final observed day (`history[-1]`) before running deterministic autoregressive transitions.
- The four domain interventions (Bay Marine Heatwave `+3 K t2m / +15% tcwv`, Arabian Pressure Anomaly `-400 Pa`, Bay Pressure Anomaly `-600 Pa`, and Arabian Wind Stall `-40% u10/v10`) are **counterfactual initial-condition sensitivity experiments**, not continuously forced cyclone simulations or validated real-world cyclone track/intensity forecasts.

## 3. Agriculture & Soil-Water Proxy (`soil_water_proxy`)
- The regional soil-water proxy (`impacts/rainfall.py`) is a simplified single-layer water bucket (`capacity = 150 mm`, `initial_moisture = 50 mm`, fixed `daily_et = 4 mm/day`).
- It provides an illustrative indicator of relative dry-spell stress or saturation/drainage under model rainfall shifts—**not** agronomic ground truth, crop yield prediction, or irrigation scheduling advice.

## 4. Wind Corridor Proxy (`10 m` vs Hub Height)
- Model wind channels (`u10`, `v10`) represent **10-meter surface winds**, whereas utility-scale wind turbines operate at **80–120 m** hub heights.
- Wind-speed magnitude ($\sqrt{u_{10}^2 + v_{10}^2}$) drops over Tamil Nadu (`8–13°N, 76–80°E`) and Gujarat (`20–24°N, 68–73°E`) measure surface-layer sensitivity only, not turbine power curves or MWh generation guarantees.

## 5. Validation Partition & Horizon Scope
- Held-out quantitative skill/RMSE/CSI and official V4-B shock benchmarks were evaluated across all `718` windows of the **2018–2019 `val` split** (`split_dates_sha256 = 86bb7cd13692cd582d520c2dfe461969ffd4df0d45f47ee60c1a3dbd2e5e0a0f`).
- The supplementary 14-day counterfactual sensitivity summary (`use_case_interventions.val_summary`) evaluates a **sampled validation subset** (`72` windows at `window_stride=10` out of `718` available `val` windows) and is exploratory sensitivity evidence rather than an exhaustive full-validation-split qualification.
- For Western Ghats coastal heavy-rain shifts (`> 10 mm/day`), the report explicitly separates **regional-mean heavy-rain days** (days where spatial-mean `tp` over the mask exceeds `10 mm/day`) from **grid-cell heavy-rain exceedances** (total `(day, cell)` pairs exceeding `10 mm/day`).
- The **2020–2021 `test` split** remains sealed and untouched.
- Free-running `10`-day and `14`-day rollouts are verified for finiteness, determinism, and documented physical bounds (`tp >= 0`, `tcwv >= 0`, `t2m ∈ [233.15, 333.15] K`); extended-lead (`Day 8–14`) forecast skill can be negative relative to persistence/climatology and is reported transparently without clamping.

