# Monsoon Twin — Shared Interface Contracts

> **Version:** 1.0.0 (Frozen at H0)  
> **Status:** Active Contract  
> **Authority:** `docs/monsoon-audit/Monsoon_PRD_v3.md` (Sections 16, 20, 22, 23, 28)

---

## 1. Scientific Engine Interface (`inference.engine`)

Owner: **Vicky** (Implementation), **Harshita** (Consumer & Contract)

```python
def load_engine(artifact_dir: str, device: str = "cpu") -> ClimateEngine:
    """Loads and warms up the ClimateEngine. Must fail fast if artifacts are missing."""
    ...

class ClimateEngine(Protocol):
    def metadata(self) -> dict:
        """Returns engine metadata dictionary."""
        ...

    def rollout(
        self,
        history_physical: np.ndarray,      # shape: [3, 6, 32, 36], float32, physical units, oldest first
        phase: list[float],                # [sin, cos] floats (2 elements) for the last observed day
        steps: int,                        # integer 1..14 (official evaluation uses 10)
        delta_physical: np.ndarray | None = None  # shape: [6, 32, 36] float32 or None
    ) -> np.ndarray:                       # returns shape: [steps, 6, 32, 36], float32, physical units
        ...
```

### Invariants:
1. **Grid dimensions:** 32 latitudes (`lat[i] = 6.5 + i`, `i=0..31`), 36 longitudes (`lon[j] = 65.5 + j`, `j=0..35`). Rows increase south to north (index 0 is south: 6.5°N, index 31 is north: 37.5°N).
2. **Channel ordering & physical units:**
   - Index 0: `t2m` (2-metre temperature) — Kelvin (K)
   - Index 1: `tp` (total precipitation) — mm/day (strictly >= 0.0)
   - Index 2: `u10` (10-metre eastward wind) — m/s
   - Index 3: `v10` (10-metre northward wind) — m/s
   - Index 4: `msl` (mean sea level pressure) — Pascal (Pa)
   - Index 5: `tcwv` (total column water vapour) — kg/m²
3. **Delta application:** The caller passes `delta_physical` to `engine.rollout()`. The engine applies the perturbation **exactly once** to the last observed day (`history_physical[-1]`) prior to normalisation. The HTTP / platform layer **must not** apply the delta a second time.
4. **Phase recurrence:** For angle increment $a = 2\pi/365$:
   - $s_{t+1} = s_t \cos(a) + c_t \sin(a)$
   - $c_{t+1} = c_t \cos(a) - s_t \sin(a)$
   The rollout consumes the source day phase and advances after each predicted step.
5. **No mutation:** The engine copies input arrays and leaves caller buffers unmodified.

---

## 2. Official Benchmark HTTP API (`serve.py`)

Owner: **Harshita**

- **Host & Port:** `0.0.0.0:8000` (`python serve.py --port 8000`)
- **Isolation:** Independent of frontend or product adapter. Runs with 0 external dependencies on training or visualization libraries.

### `POST /health`
- **Request:** Empty body.
- **Response:**
  - Status `200 OK`: `{"status": "ready", "model_name": "<name>"}` (returned only after model load and CPU warm-up).
  - Status `503 Service Unavailable`: `{"status": "loading"}` if not yet ready.

### `POST /simulate`
- **Request Body (JSON):**
  ```json
  {
    "init_states": [...],       // [3, 6, 32, 36] nested float list OR {"b64": "<base64_str>", "shape": [3, 6, 32, 36]}
    "doy_sincos": [0.123, 0.987], // [sin, cos] floats
    "steps": 10,                // integer 1..14 (reject boolean and floats)
    "perturbation": [...]       // optional: null OR [6, 32, 36] nested float list OR {"b64": "...", "shape": [6, 32, 36]}
  }
  ```
- **Response Body (JSON):**
  ```json
  {
    "rollout": [[...]],         // [steps, 6, 32, 36] nested float list
    "inference_ms": 142.5       // float milliseconds spent in engine rollout
  }
  ```
- **Error Status:** HTTP `422 Unprocessable Entity` for invalid inputs, shapes, non-finite values, or out-of-range parameters. Never return HTTP 200 with an error payload. No redirects.

---

## 3. Product Adapter & Scenario Orchestration

Owner: **Harshita**

- **BaseContext:**
  - `schema_version`: `"1.0.0"`
  - `input_history_hash`: canonical SHA-256 of float32 contiguous bytes
  - `grid_hash`: canonical SHA-256 of coordinates
  - `phase`: `[sin, cos]`
  - `steps`: `1..14`
  - `model_hash`: engine checkpoint identifier
  - `transform_version`: normalization version
  - `source_provenance`: e.g. `"demo_2016_monsoon"`, `"user_upload"`
  - `observed_dates`: optional list of 3 strings `["YYYY-MM-DD", ...]`

- **ScenarioConfig:**
  - `scenario_id`: UUID or slug (e.g. `"prime"`, `"alt-bay-warm"`)
  - `name`: Human-readable label
  - `base_context_hash`: Hash of parent BaseContext
  - `physical_delta_hash`: SHA-256 of delta tensor
  - `physical_delta`: `[6, 32, 36]` float32 or None
  - `region_geometry`: optional bounding box `{lat_min, lat_max, lon_min, lon_max}`
  - `intervention_description`: string explanation
  - `revision`: integer sequence counter

- **ScenarioRun:**
  - `run_id`: UUID
  - `scenario_revision`: integer
  - `state`: `"draft"` | `"queued"` | `"running"` | `"succeeded"` | `"failed"` | `"stale"`
  - `started_at`: ISO-8601 string or null
  - `completed_at`: ISO-8601 string or null
  - `error`: string or null
  - `rollout`: `[steps, 6, 32, 36]` float32 or null
  - `timing`: `{"inference_ms": float, "total_ms": float}`
  - `output_hash`: SHA-256 of rollout tensor

---

## 4. Official Shock Presets

1. **Bay of Bengal (`warm_ocean`):**
   - Latitudes: 8.0°N to 20.0°N inclusive (indices `rows 2..13`, 12 rows)
   - Longitudes: 82.0°E to 94.0°E inclusive (indices `cols 17..28`, 12 cols)
   - Selected cells: exactly 144 cells.
   - Perturbation values:
     - Channel 0 (`t2m`): `+3.0` K
     - Channel 5 (`tcwv`): `+0.15 * final_input_tcwv`
     - Other channels: `0.0`
2. **Arabian Sea (`monsoon_stall`):**
   - Latitudes: 8.0°N to 20.0°N inclusive (indices `rows 2..13`, 12 rows)
   - Longitudes: 65.0°E to 75.0°E inclusive (indices `cols 0..9`, 10 cols)
   - Selected cells: exactly 120 cells.
   - Perturbation values:
     - Channel 2 (`u10`): `-0.4 * final_input_u10`
     - Channel 3 (`v10`): `-0.4 * final_input_v10`
     - Other channels: `0.0`
3. **Null Shock:**
   - All zeros `[6, 32, 36]`.

---

## 5. Regional Impact Calculations

- **Region mask:** `[32, 36]` float array in `[0.0, 1.0]`.
- **Area weights:** $W_i = \cos(\text{radians}(\text{lat}[i]))$, normalized by $\sum_{i,j \in R} W_i \cdot \text{mask}_{i,j}$.
- **Daily regional mean rain:** $\bar{R}_t = \frac{\sum_{i,j} W_i \cdot \text{mask}_{i,j} \cdot \text{tp}_{t,i,j}}{\sum_{i,j} W_i \cdot \text{mask}_{i,j}}$ (mm/day).
- **Cumulative rain:** $C = \sum_{t=0}^{\text{steps}-1} \bar{R}_t$ (mm).
- **Heavy rain event threshold:** strict $\text{tp} > 10.0$ mm/day for benchmark layer.
