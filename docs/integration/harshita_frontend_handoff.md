> **Historical pre-merge instructions:** The current platform uses a separate official HTTP engine, explicit origins and isolated replay-capable contexts. Some commands and gap statements below are obsolete. Use [Post-training reconciliation](POST_TRAINING_RECONCILIATION.md) for current startup/API instructions.

# Multiverse of Monsoon — Production Backend Handoff for Harshita

**Production Model:** `C3-A` (`MonsoonResCNN-1.0.0`, `179,286` parameters)  
**Production Checkpoint:** `checkpoints/model.pt` (`sha256: 502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`)  
**Production Artifacts:** `artifacts/` (`manifest.json`, `static.npz`, `transforms.json`)  
**Status:** Experimentation frozen; `C5-A` and `C6-A` are research-only challengers and must **not** be selected by production servers.

---

## A. Project Overview
**Multiverse of Monsoon** is a deterministic, CPU-only AI climate digital twin of Indian monsoon atmospheric dynamics (`32 × 36` 1.0° grid, `6.5°N–37.5°N`, `65.5°E–100.5°E`). Given a 3-day physical atmospheric history (`[3, 6, 32, 36]`) and seasonal day-of-year `[sin, cos]` phase, the engine autoregressively forecasts `1..14` daily steps (default `10`) and simulates **counterfactual interventions** (e.g., Bay of Bengal warming, Arabian Sea monsoon stall, or custom regional perturbations) applied once to the last observed day prior to normalization.

---

## B. Architecture
The repository exposes two independent FastAPI servers backed by the same `inference/engine.py` (`ClimateEngine`):

1. **Product Adapter Server (`python -m dashboard.serve_dashboard`, default port `8080`)** — **Use this for the Frontend UI/UX.**
   ```
   Frontend (React/Vite/HTML)
     ──► product_api/app.py (FastAPI + CORSMiddleware allow_origins=["*"])
           ├──► product_api/inputs.py       (input validation + 2016 demo fixture)
           ├──► scenarios/manager.py        (BaseContext, Prime + up to 3 alternates, compare, export)
           ├──► scenarios/presets.py        (bay_warm_ocean, arabian_monsoon_stall, null, custom)
           ├──► impacts/rainfall.py         (cosine-lat weighted rainfall & soil-water proxy)
           └──► inference/engine.py         (ClimateEngine -> C3-A MonsoonResCNN on CPU)
   ```
2. **Official Benchmark Server (`python serve.py`, default port `8000`)** — Stateless benchmark/evaluation endpoint (`GET/POST /health`, `POST /simulate`), **no CORS middleware**, independent of `product_api`.

---

## C. Local Setup & Startup
Use the Python environment that has FastAPI, Uvicorn, PyTorch, and NumPy installed (e.g. `..\monsoon-validator-venv\Scripts\python.exe`):

- **Start Product Adapter Server (Frontend Backend, port 8080):**
  - Local-only (safe default `--host 127.0.0.1`):
    ```powershell
    ..\monsoon-validator-venv\Scripts\python.exe -m dashboard.serve_dashboard --port 8080 --artifacts artifacts
    ```
  - LAN-accessible for cross-device MacBook integration (see [harshita_cross_device_setup.md](file:///c:/Users/Vicky%20Patel/Desktop/1st%20Year/DevForge/docs/integration/harshita_cross_device_setup.md)):
    ```powershell
    ..\monsoon-validator-venv\Scripts\python.exe -m dashboard.serve_dashboard --host 0.0.0.0 --port 8080 --artifacts artifacts
    ```
  > **Important:** Run with `-m dashboard.serve_dashboard` from the repo root (or set `PYTHONPATH=.`). Running `python dashboard/serve_dashboard.py` directly fails with `ModuleNotFoundError: No module named 'product_api'`.

- **Start Official Benchmark Server (port 8000, optional):**
  ```powershell
  ..\monsoon-validator-venv\Scripts\python.exe serve.py --host 127.0.0.1 --port 8000 --artifacts artifacts
  ```
- **Runtime guarantees:** 100% offline CPU execution, zero external APIs or network calls, no `--dev-mock` flag needed.

---

## D. API Reference (Verified Against Live C3-A)

### Product Adapter API (`http://127.0.0.1:8080` or `http://<windows-lan-ip>:8080`)
CORS is enabled (`allow_origins=["*"]` by default, or configurable via `MONSOON_CORS_ORIGINS`, with `allow_credentials=False`). Verified with `Origin: http://localhost:5173`.

#### 1. `GET /api/metadata`
Returns active model metadata, grid coordinates, channel names/units, preset catalog, and `active_context` (`null` until initialized).
- **Verified Response (`200 OK`):**
  ```json
  {
    "model": { "model_name": "MonsoonResCNN-1.0.0", "model_hash": "502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8", "..." : "..." },
    "grid": { "grid_hash": "5842784d...", "num_lats": 32, "num_lons": 36, "latitudes": [6.5, "...", 37.5], "longitudes": [65.5, "...", 100.5], "resolution": "1.0 degree coarse resolution" },
    "channels": ["t2m", "tp", "u10", "v10", "msl", "tcwv"],
    "units": ["K", "mm/day", "m/s", "m/s", "Pa", "kg/m^2"],
    "presets": [
      { "id": "bay_warm_ocean", "name": "Bay of Bengal (Warm Ocean)", "type": "official" },
      { "id": "arabian_monsoon_stall", "name": "Arabian Sea (Monsoon Stall)", "type": "official" },
      { "id": "null", "name": "Null (Zero Intervention)", "type": "official" },
      { "id": "custom", "name": "Custom Intervention", "type": "custom" }
    ],
    "active_context": null
  }
  ```

#### 2. `POST /api/inputs/demo`
Loads the bundled 2016-07-13..15 monsoon demo context (`steps=10`), registers `"prime"`, and executes the baseline simulation.
- **Request:** Empty body.
- **Verified Response (`200 OK`, `~113 ms`, `1.24 MiB`):** `{ "message": "...", "context": { "context_hash": "514ee3c1...", "steps": 10, "..." : "..." }, "demo_meta": { ... }, "prime_run": { "run_id": "...", "scenario_id": "prime", "state": "succeeded", "rollout": "float[10][6][32][36]", "timing": { "inference_ms": 52.026 }, "output_hash": "..." } }`.

#### 3. `POST /api/inputs/validate`
Validates user-supplied initial state, sets `BaseContext`, and executes `"prime"`.
- **Required fields:** `init_states` (`float[3][6][32][36]` or `{"b64": "...", "shape": [3,6,32,36]}`), `doy_sincos` (`[sin, cos]`).
- **Optional fields:** `steps` (int `1..14`, default `10`), `observed_dates` (`list[str]`), `provenance` (`str`, default `"user_upload"`).
- **Error (`422`):** Invalid JSON, missing fields, bad shape, non-finite values, bool/out-of-range `steps`.

#### 4. `GET /api/scenarios`
Lists active scenarios (`config` + `latest_run` metadata with `rollout: null`).

#### 5. `POST /api/scenarios`
Registers/updates an alternate scenario and executes it immediately (requires active context; else `400`). Max **4** active scenarios (`prime` + 3 alternates; 5th returns `400`).
- **Request (`preset_type`: `"bay_warm_ocean"` | `"arabian_monsoon_stall"` | `"null"` | `"custom"`):**
  ```json
  { "scenario_id": "alt_bay", "name": "Bay Warm Ocean", "preset_type": "bay_warm_ocean" }
  ```
  For `"custom"`, optional fields: `lat_min` (`10.0`), `lat_max` (`20.0`), `lon_min` (`75.0`), `lon_max` (`85.0`), `channel_idx` (`0..5`), `delta_val` (`2.0`), `is_relative` (`false`).
- **Verified Response (`200 OK`, `~87 ms`, `1.24 MiB`):** `{ "scenario": { "scenario_id": "alt_bay", "revision": 1, "region_geometry": { ... } }, "run": { "state": "succeeded", "rollout": "float[10][6][32][36]", "timing": { ... } } }`.
- **Error (`422`):** Unknown `preset_type`, invalid `channel_idx`, or empty bounding box.

#### 6. `POST /api/compare`
Computes `alternate - prime` difference tensor and per-channel summary stats.
- **Request:** `{ "alternate_id": "alt_bay", "prime_id": "prime" }` (defaults `"alt_1"`, `"prime"`).
- **Verified Response (`200 OK`, `1.23 MiB`):** `{ "alternate_id": "alt_bay", "prime_id": "prime", "steps": 10, "channel_stats": { "t2m": { "min": -0.945, "max": 3.513, "mean": 0.319, "std": 0.880, "max_abs": 3.513 }, ... }, "difference_rollout": "float[10][6][32][36]" }`.
- **Error (`400`):** Missing completed run for either scenario.

#### 7. `POST /api/impact/rainfall`
Computes cosine-latitude weighted regional rainfall metrics, daily timeseries, `soil_water_proxy`, and optional Prime comparison.
- **Request:** `{ "scenario_id": "alt_bay", "compare_with_prime": true, "user_heavy_threshold": 25.0, "region_bounds": { "lat_min": 8.0, "lat_max": 28.0, "lon_min": 68.0, "lon_max": 90.0 } }` (all optional; defaults to `"prime"`, `false`, `25.0`, full grid).
- **Verified Response (`200 OK`):** `{ "scenario_id": "alt_bay", "impact": { "steps": 10, "cumulative_rainfall_mm": ..., "max_daily_rainfall_mm": ..., "benchmark_heavy_days": ..., "user_heavy_days": ..., "dry_days": ..., "timeseries": { ... }, "soil_water_proxy": { ... }, "disclosures": { ... } }, "comparison": { "prime_cumulative_mm": 64.93, "alternate_cumulative_mm": 71.1, "delta_cumulative_mm": 6.17, "percentage_change": 9.5, "daily_differences_mm_day": [...] } }`.

#### 8. `POST /api/scenarios/export`
Exports all active scenarios, deltas, and rollouts with a SHA-256 `bundle_hash` (`~5.04 MiB` for 4 scenarios).

### Official Benchmark API (`http://127.0.0.1:8000`, `serve.py`)
- `GET/POST /health` → `200 OK`: `{"status": "ready", "model_name": "MonsoonResCNN-1.0.0"}` (or `503`).
- `POST /simulate` → Request: `{"init_states", "doy_sincos", "steps", "perturbation" (optional)}`; Response (`~106 ms`, `1.24 MiB`): `{"rollout": float[steps][6][32][36], "inference_ms": 27.092}`; Invalid input → `422` `{"error": "HTTPException", "detail": "..."}`.

---

## E. Complete Simulation Workflow (Step-by-Step)
1. **Load metadata:** `GET /api/metadata` → verify `model.model_name === "MonsoonResCNN-1.0.0"`, cache `grid.latitudes`, `grid.longitudes`, `channels`, `units`, `presets`.
2. **Initialize & run baseline (`Prime`):** `POST /api/inputs/demo` (or `POST /api/inputs/validate`) → store `context` and `prime_run.rollout`.
3. **Create & run intervention:** `POST /api/scenarios` with `preset_type` (`"bay_warm_ocean"`, `"arabian_monsoon_stall"`, `"null"`, or `"custom"`) → store `run.rollout`.
4. **Compare:** `POST /api/compare` with `{"alternate_id": "...", "prime_id": "prime"}` → render `difference_rollout` & `channel_stats`.
5. **Regional impact & soil-water proxy:** `POST /api/impact/rainfall` with `compare_with_prime: true` and optional `region_bounds`.
6. **Export:** `POST /api/scenarios/export` → download JSON bundle (`bundle_hash` included).

---

## F. Climate Data Reference
- **Grid:** `32 × 36` (`1.0°` spacing). `latitudes[0] = 6.5°N` (South) to `latitudes[31] = 37.5°N` (North); `longitudes[0] = 65.5°E` (West) to `longitudes[35] = 100.5°E` (East). Note: canvas/map rendering typically flips row index `0` vs `31` so North is at the top!
- **Channels (exact index order):**
  0. `t2m` — 2-metre temperature (`K`; convert to `°C` via `K - 273.15` for display)
  1. `tp` — Total precipitation (`mm/day`, clamped `>= 0.0`)
  2. `u10` — 10-metre eastward wind (`m/s`)
  3. `v10` — 10-metre northward wind (`m/s`)
  4. `msl` — Mean sea-level pressure (`Pa`; divide by `100` for `hPa`)
  5. `tcwv` — Total column water vapour (`kg/m^2`)
- **Horizon:** `steps` integer `1..14` (default `10`).

---

## G. Intervention Reference
| `preset_type` | Region | Perturbation | Cells |
|---|---|---|---:|
| `bay_warm_ocean` | `8°N–20°N`, `82°E–94°E` (rows `2..13`, cols `17..28`) | `t2m +3.0 K`, `tcwv +15%` | 144 |
| `arabian_monsoon_stall` | `8°N–20°N`, `65°E–75°E` (rows `2..13`, cols `0..9`) | `u10 -40%`, `v10 -40%` | 120 |
| `null` | Full grid | All zeros (`0.0`) | 0 |
| `custom` | `lat_min..lat_max` (`6.5..37.5`), `lon_min..lon_max` (`65.5..100.5`) | Single `channel_idx` (`0..5`), `delta_val` (abs or relative) | `>= 1` |

---

## H. Frontend Integration Recommendations
- **State caching:** Cache `prime_run.rollout` and each alternate `run.rollout` client-side since `GET /api/scenarios` omits `rollout` arrays (`1.24 MiB` each).
- **Map rendering:** Flip latitude axis (`row 31 = 37.5°N` top, `row 0 = 6.5°N` bottom); overlay `region_geometry` bounding box on difference maps (`difference_rollout[day][channel]`).
- **Loading & error states:** Rollouts complete in `~90–120 ms` on CPU; handle `400` (no active context / >4 scenarios) and `422` (validation errors) using `detail` from JSON.

---

## I. Known Limitations & Backend Gaps (Honest Assessment)
1. **No `/health` on `product_api` (port 8080):** Use `GET /api/metadata` for readiness on port 8080 (`/health` is only on `serve.py` port 8000).
2. **No `GET /api/scenarios/{id}` or `DELETE /api/scenarios/{id}`:** Max 4 scenarios (`prime` + 3 alternates); updating an existing `scenario_id` overwrites it and increments `revision`.
3. **No `POST /api/scenarios/import` endpoint:** Exported bundles cannot be re-imported into the server via API.
4. **Single in-memory session:** `ScenarioManager` is shared per server process (no multi-user session IDs or persistence across restarts).
5. **No live V4-A/V4-B diagnostics endpoint:** Server provides `compare` and `impact/rainfall`; static scientific qualification metrics are in `reports/science/`.
6. **Single-channel custom box:** `custom` preset modifies one `channel_idx` per scenario.

---

## J. Verification Evidence (Live C3-A)
- **Platform Unit Tests:** `..\monsoon-validator-venv\Scripts\python.exe -m unittest discover -s tests/platform` -> **`24` tests OK** (`Ran 24 tests`).
- **Live HTTP Verification (`artifacts/` C3-A):**
  - `serve.py` (`8011`): `GET /health` -> `200` (`MonsoonResCNN-1.0.0`); `POST /simulate` -> `200` (`106.03 ms` wall, `27.09 ms` inference, `[10,6,32,36]`, `1.24 MiB`); `steps=99` -> `422`.
  - `dashboard.serve_dashboard` (`8012`): `GET /api/metadata` with `Origin: http://localhost:5173` -> `200` (`access-control-allow-origin: http://localhost:5173`); `POST /api/inputs/demo` -> `200` (`113.34 ms`); `POST /api/scenarios` (`bay_warm_ocean`, `arabian_monsoon_stall`, `custom`) -> `200`; `preset_type="nonexistent"` -> `422`; `POST /api/compare` -> `200`; `POST /api/impact/rainfall` -> `200`; `POST /api/scenarios/export` -> `200` (`5.04 MiB`).
- **Protected Checkpoints Unchanged:**
  - `checkpoints/model.pt`: `502956977A1BCE67BE2C512B5886C8C907B439DD57F86CD0926345622A55DDE8`
  - `checkpoints/candidates/c5/c5a_retry/model.pt`: `35D2A35C0B98F0C53D884546D975616CCC7C1F47929391A16D3B3684F48E51E9`

