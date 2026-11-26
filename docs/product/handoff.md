# Milestone Handoff Document

> **Branch:** `feat/harshita-platform`  
> **Milestones:** H0 (Contract Freeze) & H1 (Platform Architecture & Server Integration)  
> **Updated:** 2026-11-26

---

## 1. Completed Deliverables (Harshita's Scope)

1. **Contracts & Schemas (H0 Freeze):**
   - `contracts/INTERFACES.md`: Frozen engine protocol (`load_engine`, `rollout`), HTTP spec (`/health`, `/simulate`), presets, coordinates, and impact formulas.
   - `contracts/schemas/`: 5 JSON validation schemas (`engine_metadata.json`, `scientific_report.json`, `simulate_request.json`, `simulate_response.json`, `product_error.json`).
   - `contracts/engine.py`: Safe array decoding (`decode_array`), little-endian canonical hashing (`canonical_tensor_hash`, `canonical_context_hash`, `compute_grid_hash`), step and phase validators.

2. **Official Benchmark API Server (`serve.py`):**
   - Implemented standalone benchmark server binding `0.0.0.0:8000`.
   - `POST /health`: Returns 200 with status `ready` and `model_name` after warmup; returns 503 if not loaded.
   - `POST /simulate`: Accepts both nested lists and base64 payloads; validates shapes, finite values, non-negative rain, bounds; executes model rollout; reports genuine `inference_ms`.

3. **Product Adapter & Scenario Manager (`product_api/` & `scenarios/`):**
   - `scenarios/presets.py`: Official Bay of Bengal (+3K SST, +15% TCWV, 144 cells), Arabian Sea (-40% winds, 120 cells), Null shock, and custom box presets.
   - `scenarios/manager.py`: BaseContext, ScenarioConfig, and ScenarioRun state machines with revision tracking, Prime baseline, and difference comparisons.
   - `product_api/inputs.py`: User input validation and bundled 2016 Monsoon demo fixture (P02).
   - `product_api/app.py`: Product REST API for scenario creation, execution, comparison, and deterministic JSON export/import.

4. **Regional Rainfall Impact & Soil Water Proxy (`impacts/`):**
   - `impacts/rainfall.py`: Cosine-latitude area-weighted regional aggregation, daily mean rainfall timeseries, cumulative accumulation, benchmark heavy rain count (>10mm/day), user threshold analysis, and transparent 1-layer soil moisture bucket proxy (I03).
   - `docs/product/impact_formulas.md`: Full formula register, parameter disclosures, and agronomic/flood limitations.

5. **Offline Dashboard UI (`dashboard/`):**
   - `dashboard/static/index.html`: 100% self-contained offline SPA.
   - Dual-world side-by-side maps (Prime, Alternate, and Diverging Difference).
   - Synchronized lead day slider (1..10 days).
   - North-up canvas raster rendering (inverting south-to-north row order to screen y).
   - Interactive hover cell inspector with physical values and coordinates.
   - Scenario export with SHA-256 integrity hash for deterministic replay.
   - Mounted at `http://localhost:8080/` via `product_api`.

6. **Automated Platform Test Suite (24 Tests Passing):**
   - `tests/platform/test_official_api.py`: 11 tests (health checks, 1/10/14 horizons, base64 tolerance, zero-shock equality T05, official presets, input immutability, invalid steps/phase/bounds).
   - `tests/platform/test_impacts.py`: 5 tests (latitude weights, uniform field analytic match, empty region error, comparison indicators, soil proxy mass balance).
   - `tests/platform/test_product_api.py`: 5 tests (metadata, demo lifecycle, create & compare scenarios, rainfall impact, export bundle).
   - `tests/platform/test_array_path.py`: 3 tests (grid corners T01, marked cell identity preservation, screen row inversion logic).

---

## 2. Dependencies & Handoff for Vicky

- **Vicky's Scope:**
  - `inference/engine.py`: Implement `load_engine(artifact_dir, device="cpu") -> ClimateEngine` adhering to `contracts/engine.py`.
  - Checkpoint artifacts: Saved weights and transforms under `artifacts/`.
  - `reports/science/summary.json`: Scientific evaluation metrics adhering to `contracts/schemas/scientific_report.json`.
- **Integration Readiness:**
  - As soon as Vicky places `inference/engine.py` and weights in `artifacts/`, `serve.py` and `product_api` will seamlessly load the genuine model instead of requiring `--dev-mock`.

---

## 3. How to Run

1. **Run Official Benchmark Server:**
   ```bash
   python serve.py --port 8000 --dev-mock
   ```
2. **Run Offline Dashboard & Product Adapter:**
   ```bash
   python dashboard/serve_dashboard.py --port 8080 --dev-mock
   # Open http://localhost:8080 in any browser
   ```
3. **Run Platform Tests:**
   ```bash
   python -m unittest discover -s tests/platform
   ```
