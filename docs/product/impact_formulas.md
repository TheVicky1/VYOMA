# Monsoon Rainfall Stress Explorer — Impact Metric Register

> **Maintained by:** Harshita  
> **Authority:** PRD v3 Section 8 (I01, I02, I03)

---

## 1. Area-Weighted Regional Rainfall Aggregation

- **Spatial Coordinate Weighting:**  
  Cells span latitudes $6.5^\circ\text{N}$ to $37.5^\circ\text{N}$. The surface area of each grid cell decreases poleward in proportion to $\cos(\phi_i)$.
  $$W_i = \cos(\text{radians}(\text{lat}[i]))$$
  For a regional mask $M_{i,j} \in [0, 1]$, the total regional weight is:
  $$\Omega = \sum_{i=0}^{31} \sum_{j=0}^{35} W_i \cdot M_{i,j}$$
  *Guard:* If $\Omega \le 0$, the calculation raises an explicit error and stops.

- **Daily Regional Mean Rainfall ($\bar{R}_t$):**
  $$\bar{R}_t = \frac{\sum_{i,j} W_i \cdot M_{i,j} \cdot \text{tp}_{t,i,j}}{\Omega} \quad [\text{mm/day}]$$

- **Cumulative Regional Precipitation ($C$):**
  $$C = \sum_{t=0}^{\text{steps}-1} \bar{R}_t \quad [\text{mm}]$$

---

## 2. Thresholds and Event Classifications

1. **Benchmark Heavy Rainfall Day:**
   - Strict threshold: $\bar{R}_t > 10.0\text{ mm/day}$.
   - Sourced directly from benchmark scoring helpers (`score_csi > 10`).
2. **User Heavy Precipitation Alert:**
   - Default configurable threshold: $> 25.0\text{ mm/day}$ (or custom).
   - Distinctly labelled as user-defined to avoid confusing with official meteorological criteria.
3. **Dry / Low Rain Day:**
   - Threshold: $\bar{R}_t < 1.0\text{ mm/day}$.
4. **Active Grid Cell Fraction:**
   - Fraction of regional cells exceeding threshold on day $t$:
     $$f_t = \frac{1}{N_{\text{active}}} \sum_{(i,j) \in R} \mathbb{I}(\text{tp}_{t,i,j} > \text{threshold})$$

---

## 3. Scenario Comparison Indicators

Between Prime ($P$) and Alternate ($A$):
- **Accumulation Difference:** $\Delta C = C_A - C_P\text{ [mm]}$
- **Relative Difference:** $\frac{\Delta C}{C_P} \times 100\% (C_P > 0); null with an explicit reason when the Prime accumulation is zero$
- **Heavy Rain Day Delta:** $\Delta D_{\text{heavy}} = D_{\text{heavy}, A} - D_{\text{heavy}, P}$

---

## 4. Soil Water Proxy Model (I03)

- **Bucket Mass Balance:**
  $$S_{t+1} = \text{clip}(S_t + \bar{R}_t - \text{ET}_t - D_t, 0, S_{\max})$$
- **Assumed Parameters:**
  - $S_{\max} = 150.0\text{ mm}$ (Field Capacity)
  - $S_0 = 50.0\text{ mm}$ (Initial Soil Moisture)
  - $\text{ET}_t = 4.0\text{ mm/day}$ (Evapotranspiration Estimate)
  - $D_t = \max(0, S_t + \bar{R}_t - \text{ET}_t - S_{\max})$ (Surface Drainage / Runoff)

---

## 5. Explicit Data Disclosures & Boundaries (I02)

- **No False Agronomic Claims:** This proxy illustrates hydrological stress sensitivity. It does not model specific soil horizons, crop root depth, or irrigation regimes.
- **No Flood Depth Claims:** 1-degree resolution ($~111\text{ km}$) represents regional areal means, not river basin runoff or local urban flood heights.
- **Temperature Exposure:** Mean 2-meter temperature ($t2m$) is reported in Celsius ($K - 273.15$); it is **not** daily maximum temperature ($t_{\max}$) and cannot be claimed as an official heatwave index.

## Additional streak indicators

Longest low-rain streak counts consecutive forecast days with full-precision regional mean below 1 mm/day. Longest heavy-rain streak uses strictly greater than 10 mm/day. Temperature exposure counts days with regional daily mean above 35°C. These are transparent scenario indicators, not official drought, flood, heatwave or crop advisories. Means use cosine-latitude weights; cell fractions use selected-cell counts and are not area fractions.
