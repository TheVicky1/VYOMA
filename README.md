<div id="top"></div>

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/vyora-logo-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="./assets/vyora-logo-light.svg" />
  <img src="./assets/vyora-logo-dark.svg" alt="VYORA Wordmark Logo" width="800" />
</picture>

# Multiverse of Monsoon (Track 2) - VYORA

**Atmospheric Intelligence. Reimagined.**  
*Offline 1°×1° Indian Monsoon Digital Twin, Counterfactual Intervention Engine, and Interactive Explorer.*

<br />

[![Python 3.12](https://img.shields.io/badge/Python-3.12-0A1628.svg?style=for-the-badge&logo=python&logoColor=62F5FF)](https://www.python.org/)
[![PyTorch CPU](https://img.shields.io/badge/PyTorch-CPU_Only-0A1628.svg?style=for-the-badge&logo=pytorch&logoColor=62F5FF)](https://pytorch.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-serve.py-0A1628.svg?style=for-the-badge&logo=fastapi&logoColor=62F5FF)](serve.py)
[![Model](https://img.shields.io/badge/Model-MonsoonResCNN--1.0.0-0E7490.svg?style=for-the-badge)](checkpoints/model.pt)
[![Offline Ready](https://img.shields.io/badge/Runtime-100%25_Offline-0E8A16.svg?style=for-the-badge)](artifacts/manifest.json)
[![Science Tests](https://img.shields.io/badge/Science_Tests-110_Passed-0E8A16.svg?style=for-the-badge)](tests/science/)

<br />

[Overview](#overview) -
[Architecture](#system-architecture) -
[Model Spec](#model-architecture-and-io-specification) -
[Workflow A: Evaluator Server](#workflow-a-official-evaluator-server) -
[Workflow B: Local Dashboard](#workflow-b-local-dashboard-and-product-adapter-api) -
[Workflow C: Training & Eval](#workflow-c-training-and-evaluation-pipeline) -
[Benchmarks & Limits](#scientific-evidence-cpu-benchmarks-and-limitations) -
[Troubleshooting](#troubleshooting)

</div>

---

<div align="center">
  <h2 id="overview">Overview</h2>
</div>

**Multiverse of Monsoon (VYORA)** is a self-contained, offline daily Indian monsoon digital twin built for **Track 2**. It runs genuine learned autoregressive inference using **`MonsoonResCNN-1.0.0` (C3-A)** on a `32 × 36` (`1° × 1°`, `6.5°N-37.5°N`, `65.5°E-100.5°E`) atmospheric grid.

### What the System Does
1. **Timeline Prime (Forecasting):** Takes 3 consecutive days of 6-channel Indian atmospheric state `(3, 6, 32, 36)` plus day-of-year phase `doy_sincos` and autoregressively rolls forward `1` to `14` daily steps in physical units.
2. **Multiverse Branching (Counterfactual Interventions):** Accepts an optional physical perturbation tensor `(6, 32, 36)` added once to the final input day `init_states[-1]`, enabling controlled local shock experiments (e.g., Bay of Bengal warming, Arabian/Bay pressure anomalies, Arabian wind stall) with exact zero-shock identity.
3. **Interactive Explorer & Impact Analysis:** Provides a local dashboard (`dashboard.serve_dashboard`) separated from `serve.py`, backed by live HTTP calls to the official engine, rainfall/soil-water proxy calculations, replay verification, and Model Evidence diagnostics.

### Key Capabilities
- **Genuine Trained Weights (Plain Git, No LFS):** `checkpoints/model.pt` (`726,425` bytes, SHA-256 `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`) and `artifacts/` (`static.npz`, `transforms.json`, `manifest.json`) are committed directly as plain Git files with zero runtime downloads.
- **Strict Separation of Services:** Root `serve.py` (port `8000`) is the official evaluator server; `dashboard.serve_dashboard` (port `8080`) is the separate frontend/product adapter service.
- **Offline & Read-Only Safe:** `serve.py` binds to `0.0.0.0`, loads on CPU (`torch.set_num_threads(4)`), requires no GPU or internet, and never writes to the repository during inference.

---

<div align="center">
  <h2 id="track-2-compliance">Track 2 Judge &amp; Sandbox Compliance</h2>
</div>

Fresh execution checks and a constrained Linux rehearsal are recorded below. The separate PDF is prepared; portal submission, deadline confirmation and hidden qualification remain separate actions. See the [complete compliance audit](docs/submission/TRACK2_COMPLIANCE_AUDIT.md).

| Requirement | Status | Implementation / Evidence |
| --- | --- | --- |
| **Root `serve.py` Entrypoint** | ✅ Verified | [`serve.py`](serve.py) sits at the repository root (`python serve.py --port 8000`) and loads `MonsoonResCNN-1.0.0` via [`inference/engine.py`](inference/engine.py). |
| **API Contract Endpoints** | ✅ Verified | Implements `POST /health` (and `GET /health`), `POST /simulate`, and `GET /metadata` matching the official contract. |
| **Plain Git Weights (No LFS)** | ✅ Verified | `checkpoints/model.pt` is committed directly as a binary file ([`.gitattributes`](.gitattributes): `*.pt binary`, no `filter=lfs`). |
| **Offline / Zero Downloads** | ✅ Verified | All model weights, static fields, and transforms load locally from `checkpoints/` with SHA-256 integrity checks. |
| **CPU / Memory Sandbox Budget** | ✅ Constrained Linux pass | Four-CPU quota, strict 6 GB cap, network none, read-only repo, no GPU. Eleven 10-day HTTP calls: max `0.388226 s`; peak container memory `934 MiB`. Linux amd64 emulated on Apple Silicon; [actual evidence](reports/platform/track2-guidelines-20261127/final_linux_summary.json). A supplementary eight-call sample/shock probe stayed under `0.342 s`; these are not hidden-window timings. |
| **2-Page Brief PDF** | ✅ Prepared | [Download the separate submission PDF](docs/submission/VYOMA_Brief.pdf) ([editable doc source](docs/submission/VYOMA_Project_Brief.md)). Two pages rendered and verified; upload it separately before the organizer deadline. |

---

<div align="center">
  <h2 id="system-architecture">System Architecture</h2>
</div>

```mermaid
flowchart LR
    Judge["Official Validator / Client<br/>(HTTP JSON)"] -->|POST /health, POST /simulate| Serve["serve.py<br/>Official Inference Server (Port 8000)"]
    Serve -->|Validates schemas & bounds| Contracts["contracts/engine.py<br/>Grid, Channels, Units"]
    Serve -->|Single-flight CPU rollout| Engine["inference/engine.py<br/>MonsoonResCNN-1.0.0 (C3-A)"]
    Engine -->|SHA-256 verified load| Artifacts["checkpoints/model.pt + artifacts/<br/>static.npz, transforms.json, manifest.json"]

    Browser["Local Browser UI<br/>(dashboard/static/)"] -->|GET/POST /api/...| ProductAPI["dashboard.serve_dashboard<br/>Product Adapter API (Port 8080)"]
    ProductAPI -->|HTTP POST /simulate| Serve
    ProductAPI -->|Reads verified JSON| Reports["reports/science/<br/>Val, Shock & CPU Reports"]
```

### Repository Structure

| Path | Purpose |
| --- | --- |
| [`serve.py`](serve.py) | Root official FastAPI benchmark server (`POST /health`, `POST /simulate`, `GET /metadata`) on `0.0.0.0:8000` |
| [`inference/`](inference/) | `ClimateEngine` rollout loop, `transforms.py` (`v1_train_zscore_log1p_tp`), strict SHA-256 artifact loader |
| [`models/`](models/) | Neural architectures: production [`transition.py`](models/transition.py) (`MonsoonResCNN`) and unpromoted [`multiscale.py`](models/multiscale.py) |
| [`checkpoints/`](checkpoints/) | Production C3-A weights `model.pt` (`726,425` bytes, plain Git binary) and candidate checkpoints |
| [`artifacts/`](artifacts/) | Production `manifest.json`, `static.npz`, and `transforms.json` |
| [`contracts/`](contracts/) | Official grid/channel/unit contracts and JSON schemas (`scientific_report.json`) |
| [`dashboard/`](dashboard/) | Local Explorer runner (`serve_dashboard.py`) and vanilla HTML/CSS/JS UI (`dashboard/static/`) |
| [`product_api/`](product_api/) | Product Adapter FastAPI app (`/api/metadata`, `/api/contexts`, `/api/simulate`, `/api/science-report`, `/api/replay`) |
| [`impacts/`](impacts/) | Regional rainfall impact and `150 mm` soil-water bucket proxy (`rainfall.py`) |
| [`scenarios/`](scenarios/) | In-memory scenario manager and preset shock builders |
| [`training/`](training/) | Reproducible curriculum trainer (`train.py`), dataset loader (`dataset.py`), and losses (`losses.py`) |
| [`configs/`](configs/) | ML configs (`configs/ml/c3a.yaml`, `data.yaml`, `model.yaml`) and platform configs |
| [`evaluation/`](evaluation/) | V4-B shock causality pipeline (`shocks.py`), benchmark (`benchmark.py`), and use-case sensitivity (`use_case_shocks.py`) |
| [`scripts/`](scripts/) | Science training/eval scripts (`scripts/science/`) and platform smoke/manifest/rehearsal tools (`scripts/platform/`) |
| [`docs/`](docs/) | Scientific guardrails, CPU benchmarks, release runbook, and compliance audit |
| [`reports/`](reports/) | Verified science benchmarks (`reports/science/`) and Track 2 guideline/Linux rehearsal evidence (`reports/platform/`) |
| [`tests/`](tests/) | `110` science tests (`tests/science/`), platform API/tooling tests (`tests/platform/`), and Playwright audit (`tests/e2e/`) |

---

<div align="center">
  <h2 id="model-architecture-and-io-specification">Model Architecture & I/O Specification</h2>
</div>

The production model is **C3-A (`MonsoonResCNN-1.0.0`)** (verified in [`artifacts/manifest.json`](artifacts/manifest.json) and [`configs/ml/model.yaml`](configs/ml/model.yaml)). Experimental candidates (`c5a`, `c6a`) are retained for research provenance only and are **not** promoted.

| Parameter | Production Value |
| --- | --- |
| **Architecture** | `MonsoonResCNN` (`1.0.0`) |
| **Checkpoint** | `checkpoints/model.pt` (`726,425` bytes) |
| **Checkpoint SHA-256** | `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8` |
| **History / Context Steps** | `3` days |
| **Dynamic Channels** | `6` |
| **Static Channels** | `2` (`land_sea_mask`, `orography_m` in `artifacts/static.npz`) |
| **Phase Channels** | `2` (`sin(2*pi*doy/365)`, `cos(2*pi*doy/365)`) |
| **Hidden Channels / Blocks** | `48` channels, `4` residual blocks, `3×3` kernels, `replicate` padding, residual prediction |
| **Training Seed** | `42` |
| **Spatial Grid** | `32 × 36` (`6.5°N-37.5°N` South-to-North, `65.5°E-100.5°E` West-to-East) |
| **Input Shapes** | `init_states`: `[3, 6, 32, 36]`, `doy_sincos`: `[2]`, `perturbation`: `[6, 32, 36]` or `null` |
| **Output Shape** | `rollout`: `[steps, 6, 32, 36]` (`steps` in `1..14`, default `10`), `inference_ms`: `float` |

### Dynamic Channels (Exact Order & Physical Units)

| Index | Channel | Meaning | Physical Unit |
|---:|---|---|---|
| `0` | `t2m` | 2-meter air temperature | `K` |
| `1` | `tp` | Total daily precipitation | `mm/day` |
| `2` | `u10` | 10-meter eastward wind | `m/s` |
| `3` | `v10` | 10-meter northward wind | `m/s` |
| `4` | `msl` | Mean sea-level pressure | `Pa` |
| `5` | `tcwv` | Total column water vapour | `kg/m^2` |

### Dataset & Splits (Training Provenance)

- **Dataset:** `india_climate_train.nc` (`6,209` daily frames, `2005-01-01` to `2021-12-31`, `32 × 36`) from the official `yug-monsoon-kit` (`v1.0.0`).
- **Splits (`configs/ml/data.yaml`):**
  - `train`: `2005-01-01` to `2017-12-31`
  - `val`: `2018-01-01` to `2019-12-31` (`718` 10-day windows / `714` 14-day windows)
  - `test`: `2020-01-01` to `2021-12-31` (**sealed and untouched**)
- **Important:** Judges do **not** need `india_climate_train.nc` to run inference or evaluate `serve.py`. All required weights and static fields are already committed in the repository.

---

<div align="center">
  <h2>Prerequisites & Environment Setup</h2>
</div>

- **Python:** `3.11+` (`3.12` tested reference on Windows and Linux)
- **Hardware:** Standard CPU (`4` threads configured by `serve.py`); no GPU required for inference.
- **Working Directory:** Run all commands from the repository root (`DevForge/`).

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

---

<div align="center">
  <h2 id="workflow-a-official-evaluator-server">Workflow A: Official Evaluator Server (serve.py)</h2>
</div>

This is the standalone entrypoint used by the Track 2 sandbox.

### 1. Start the Official Server (from repo root)
```bash
python serve.py --port 8000
```
- Binds to `0.0.0.0:8000` by default (`--host 0.0.0.0`, `--artifacts artifacts`).
- Performs a synthetic 10-step CPU warmup, then marks `/health` ready.

### 2. Health Check
**Linux / macOS:**
```bash
curl -s -X POST http://localhost:8000/health
```
**Windows (PowerShell):**
```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/health
```
Expected response (`200 OK`):
```json
{"status": "ready", "model_name": "MonsoonResCNN-1.0.0"}
```

### 3. Run the Official Kit Validator
From an environment where `monsoon_r1` (`yug-monsoon-kit`) is installed:
```bash
python -m monsoon_r1.schema_validator http://localhost:8000
```
Expected output: `health: OK`, all 6 canonical list + base64 checks `OK`, `RESULT: all checks passed`.

### 4. Example `/simulate` Request & Response
**Request (`POST http://localhost:8000/simulate`):**
```bash
python -c "import json, urllib.request; d=json.load(open('demo_inputs/sample_initial_state.json')); req=urllib.request.Request('http://localhost:8000/simulate', data=json.dumps({'init_states':d['init_states'],'doy_sincos':d['doy_sincos'],'steps':10,'perturbation':None}).encode(), headers={'Content-Type':'application/json'}, method='POST'); res=json.loads(urllib.request.urlopen(req).read()); print(len(res['rollout']), len(res['rollout'][0]), len(res['rollout'][0][0]), len(res['rollout'][0][0][0]), round(res['inference_ms'], 2))"
```
Expected response JSON schema:
```json
{
  "rollout": "[[[[...]]]]  // shape [steps, 6, 32, 36] in physical units",
  "inference_ms": 25.0
}
```

---

<div align="center">
  <h2 id="workflow-b-local-dashboard-and-product-adapter-api">Workflow B: Local Dashboard & Product Adapter API</h2>
</div>

The interactive Explorer is a **local-only** web application (not a public cloud deployment). **Start `serve.py` first** (Terminal 1), then start `dashboard.serve_dashboard` (Terminal 2).

### 1. Same-Machine Startup
**Terminal 1 (Official Engine on port `8000`):**
```bash
python serve.py --port 8000
```
**Terminal 2 (Product Adapter + Dashboard UI on port `8080`):**
```bash
python -m dashboard.serve_dashboard --host 127.0.0.1 --port 8080 --simulation-url http://127.0.0.1:8000
```
Open **`http://127.0.0.1:8080`** in your browser.
- `dashboard/static/` is vanilla HTML/CSS/JS (no Node.js build step required to run the UI).
- All simulations in the dashboard proxy live requests through `product_api/app.py` (`/api/...`) to `serve.py` (`POST /simulate`).

### 2. Cross-Device LAN Setup (Optional)
If running the dashboard UI or client from another machine on the same trusted LAN (never expose port `8080` to the public internet or disable firewalls):
```powershell
$env:MONSOON_CORS_ORIGINS = "http://localhost:5173,http://<client-lan-ip>:5173"
python -m dashboard.serve_dashboard --host 0.0.0.0 --port 8080 --simulation-url http://127.0.0.1:8000
```
Connect the remote browser/client to `http://<windows-lan-ip>:8080` (use `127.0.0.1` for same-machine access).

### 3. Dashboard User Journey & Limitations
1. Open `http://127.0.0.1:8080` and verify model identity (`MonsoonResCNN-1.0.0`) via `/api/metadata`.
2. Load the bundled `demo_inputs/sample_initial_state.json`, canonical 3-day JSON, or a `< 8 MiB` 3-day NetCDF file.
3. Run the **Timeline Prime** baseline forecast (`1-14` days).
4. Select an intervention preset (Bay Marine Heatwave, Arabian Pressure `-400 Pa`, Bay Pressure `-600 Pa`, Arabian Wind Stall, or custom box) and run the counterfactual branch.
5. Compare baseline vs. alternate maps, inspect regional rainfall & `soil_water_proxy`, review the **Model Evidence** tab (`/api/science-report`), and export deterministic replay JSON.
- **Limitations:** Scenario contexts are stored in memory (`scenarios/manager.py`), intended for single-user local demo use without multi-tenant authentication.

---

<div align="center">
  <h2 id="workflow-c-training-and-evaluation-pipeline">Workflow C: Training & Evaluation Pipeline</h2>
</div>

Judges do **not** need to run training to evaluate `serve.py`. To reproduce training from scratch:

### 1. Obtain the Official Dataset
Download `india_climate_train.nc` and `stats.json` from the official `yug-monsoon-kit` (`v1.0.0` Releases) and place them at `../monsoon-data/v1.0.0/` (as configured in [`configs/ml/data.yaml`](configs/ml/data.yaml)).

### 2. Install Science / Training Dependencies
```bash
python -m pip install -r requirements/science.txt
```

### 3. Train C3-A (`scripts/science/train_c3.py`)
> Note: `train_c3.py` enforces CUDA GPU (`--preflight-only` checks GPU, protected hashes, and config without opening data).
```bash
python scripts/science/train_c3.py --config configs/ml/c3a.yaml
```
- Writes candidate checkpoints to `checkpoints/candidates/c3/c3a/model.pt` and manifests/transforms to `artifacts/candidates/c3/c3a/`, leaving production `checkpoints/model.pt` untouched.
- For baseline `MonsoonResCNN` training (`configs/ml/training.yaml`), run `python scripts/science/train_model.py`.

### 4. Evaluate on Validation Split (`2018-2019`, Sealed Test Untouched)
```bash
python scripts/science/evaluate_model.py --split val --artifact-dir artifacts --output reports/science/c3a_val_benchmark.json
python scripts/science/evaluate_shocks.py
python scripts/science/evaluate_use_case_shocks.py
```

---

<div align="center">
  <h2 id="scientific-evidence-cpu-benchmarks-and-limitations">Scientific Evidence, CPU Benchmarks & Limitations</h2>
</div>

### 1. CPU & Sandbox Performance
- **Constrained Linux Docker Rehearsal (`4` vCPUs, `5.999 GB` RAM, `--network none`, read-only repo, `/tmp` writable, commit `cee273b`):**
  - Readiness: `6.371 s` (limit `120 s`) | Peak memory: `934.2 MiB` (`979,566,592` bytes, limit `6 GB`)
  - 10-step HTTP latency (11 requests): `p50 = 0.340 s`, `p95 = 0.374 s`, `max = 0.388 s` (limit `< 5 s`)
  - Official repo scanner: `15.0 / 15.0`, `0` flags ([`official_repo_scan.json`](reports/platform/track2-guidelines-20261127/official_repo_scan.json))
- **Direct Python Engine Benchmark on Windows Host (`scripts/science/benchmark_c3a_cpu.py`, `torch 2.15.0+cpu`, `4` threads):**
  - Cold load: `11.36 ms` | Peak RSS: `212.95 MiB`
  - `steps=10`: `p50 = 22.06 ms`, `p95 = 23.11 ms` | `steps=14`: `p50 = 30.65 ms`, `p95 = 32.31 ms`
  - *Caveat:* Direct Python `ClimateEngine.rollout()` timings exclude FastAPI/HTTP serialization overhead and do not represent a constrained Linux container.

### 2. Validation Skill & Shock Causality Summary
- **Forecast Skill (`reports/science/c3a_val_benchmark.json`, `718` `val` windows):** Positive Day-4 skill vs. better of persistence/climatology across all 6 channels (`t2m +2.29%`, `tp +3.44%`, `u10 +11.23%`, `v10 +8.02%`, `msl +8.16%`, `tcwv +11.23%`); Day-4 heavy-rain CSI `0.3447`. Day-8 skill turns negative for `t2m`, `tp`, and `tcwv`, and is reported transparently without clamping.
- **V4-B Shock Causality (`reports/science/c3a_shock_benchmark.json`):** Exact zero-shock equivalence (`718/718`), Bay warming all-checks pass `703/718`, Arabian wind stall propagation `55/718` (`7.66%`).
- **Counterfactual Use-Case Sensitivity (`reports/science/use_case_shocks.json`):** Evaluated on `demo_inputs/sample_initial_state.json` and a `72`-window sampled subset (`window_stride=10`) of `714` available 14-day `val` windows. All rollouts finite and physically bounded (`tp >= 0`, `tcwv >= 0`).

### 3. Scientific Limitations (Do Not Overclaim)
- **Initial-Condition Sensitivity Only:** `ClimateEngine.rollout()` adds `delta_physical` **once** to `history[-1]`. The four use-case interventions are counterfactual initial-condition sensitivity experiments, **not** continuously forced cyclone simulations or validated real-world cyclone forecasts.
- **Coarse `1° × 1°` (~111 km) Resolution:** Grid-box daily averages (land + ocean blended along coasts); not farm-plot or district flood-depth forecasts.
- **Soil-Water Proxy:** `150 mm` single-layer bucket with fixed `4 mm/day` ET indicates relative dry-spell stress, not crop yield.
- **10 m Surface Wind:** `u10`/`v10` are `10 m` surface winds, whereas utility turbines operate at `80-120 m` hub heights.

### 4. Submission & Technical Reference Index
| Document | Description |
| --- | --- |
| 📄 [**Submission Brief (2-page PDF)**](docs/submission/VYOMA_Brief.pdf) | 2-page technical brief for Track 2 review ([editable source](docs/submission/VYOMA_Project_Brief.md)) |
| 🔎 [**Track 2 Compliance Audit**](docs/submission/TRACK2_COMPLIANCE_AUDIT.md) | Verified gates, sandbox evidence, scoring risks and final submission actions |
| 📊 [**CPU Benchmarks**](docs/science/CPU_BENCHMARKS.md) | 4-thread CPU latency, cold load, and peak RSS profile |
| 🧭 [**Use-Case Scientific Limitations**](docs/science/USE_CASE_LIMITATIONS.md) | Resolution, counterfactual scope, soil-water bucket, and 10m wind guardrails |
| 🧪 [**Use-Case Shock Report**](reports/science/use_case_shocks.json) | 4 counterfactual intervention measurements & 14-day stability results |
| 🔬 [**Official C3-A Shock Report**](reports/science/c3a_shock_benchmark.json) | V4-B shock causality benchmark + `use_case_interventions` |
| 🚀 [**Release Runbook**](docs/submission/RELEASE_RUNBOOK.md) | Release preparation, acceptance checks, and clean checkout workflow |
| ✅ [**Submission Checklist**](docs/submission/CHECKLIST.md) | Pre-submission verification checklist |
| 🐳 [**Linux Docker Rehearsal**](docs/product/VICKY_DOCKER_REHEARSAL.md) | Constrained `4 CPU / 6 GB RAM` offline container rehearsal guide |

---

<div align="center">
  <h2 id="troubleshooting">Troubleshooting</h2>
</div>

| Symptom | Cause / Fix |
| --- | --- |
| `503` on `/health` or `/simulate` | Engine still warming up (wait up to `120 s`) or wrong `--artifacts` path; run from repo root with `--artifacts artifacts`. |
| Dashboard shows `Engine unavailable` | `serve.py` is not running on port `8000`. Start `python serve.py --port 8000` before `dashboard.serve_dashboard`. |
| NetCDF upload rejected | File must be `< 8 MiB`, match exact `(time=3, channel=6, lat=32, lon=36)` coordinates, and include physical unit metadata. |
| `CUDA is required` in `train_c3.py` | Expected on CPU-only machines; `train_c3.py` is GPU-only. Inference (`serve.py`) runs on CPU without CUDA. |

---

<div align="center">
  <h2>Submission Artifacts & Credits</h2>
</div>

| Artifact | Location |
| --- | --- |
| **Root Inference Server** | [`serve.py`](serve.py) |
| **Production Weights & Manifest** | [`checkpoints/model.pt`](checkpoints/model.pt), [`artifacts/manifest.json`](artifacts/manifest.json) |
| **2-Page Project Brief** | [Project 2-Page Document (Google Docs)](https://docs.google.com/document/d/1fYWyQUnEi0QHYiXYv00G8wATmLFBoIQnJ1d5dYBu--A/edit?usp=sharing) |
| **Track 2 Compliance Audit** | [`docs/submission/TRACK2_COMPLIANCE_AUDIT.md`](docs/submission/TRACK2_COMPLIANCE_AUDIT.md) |
| **CPU & Scientific Guardrails** | [`docs/science/CPU_BENCHMARKS.md`](docs/science/CPU_BENCHMARKS.md), [`docs/science/USE_CASE_LIMITATIONS.md`](docs/science/USE_CASE_LIMITATIONS.md) |

**Credits:** Built on the official [**yug-monsoon-kit**](https://github.com/OfficialAbhinavSingh/yug-monsoon-kit) (`v1.0.0` dataset, API contract, and schema validator). See [`docs/submission/ATTRIBUTION.md`](docs/submission/ATTRIBUTION.md) for dataset and open-source library attributions.

<div align="center">

[Back to top](#top)

</div>
