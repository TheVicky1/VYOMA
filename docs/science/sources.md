# Scientific Sources, Attribution & Data Notes

## 1. Pinned Official Kit & Release
- **Repository:** `https://github.com/OfficialAbhinavSingh/yug-monsoon-kit`
- **Pinned Commit:** `689c8798bbff7f318a1e74878a6985abc646080a`
- **Release Tag:** `v1.0.0`
- **Published Checksums:**
  - `india_climate_train.nc`: `f37bdbd0bd44e6fe951adf36c9a08620075f9d17de391b04c97d61f06797903b`
  - `stats.json`: `f00103a38a93dcbaea4e4bd31da3db6862812cd2807bd2224c51264054e014a7`
  - `API_CONTRACT.md`: `e49e70c065d3b709ade37718ae2466a8e4845daaa4603b7d6793b209a3db5513`
  - `monsoon_r1_kit-1.0.0-py3-none-any.whl`: `23c983b8be2715af9b472be1a74a137820e91f3e9bd21755af450ada25000672`

## 2. Data Semantics & Conventions
- **Grid:** `32 × 36` (`lat = 6.5..37.5° N` south-to-north, `lon = 65.5..100.5° E` west-to-east).
- **Dynamic Channels:** `t2m` (K), `tp` (mm/day), `u10` (m/s), `v10` (m/s), `msl` (Pa), `tcwv` (kg/m²).
- **Static Channels:** `land_sea_mask` (fractional `0..1`), `orography_m` (surface geopotential / 9.80665).
- **Temporal Aggregation:** Non-rain fields are daily averages of 00, 06, 12, 18 UTC; `tp` is already 24h daily accumulation in mm/day (no re-aggregation or unit conversion).
- **Source Difference (WB2 vs ARCO):** WeatherBench2 archive covers training years (2005–2021) and stops after 2023-01-10; hidden evaluation dates in 2023–2024 use ARCO ERA5 with matching 1° aggregation.
- **Seasonal Phase:** `doy_sincos = [sin(2π·doy/365), cos(2π·doy/365)]` (fixed 365 denominator even in leap years, distinct from the 366-slot `stats.py` climatology).
- **Attribution:** Derived from ERA5 (Copernicus Climate Change Service) via WeatherBench2 / ARCO-ERA5 and `yug-monsoon-kit` (MIT).

