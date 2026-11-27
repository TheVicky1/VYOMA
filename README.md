<div id="top"></div>

<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./assets/vyora-logo-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="./assets/vyora-logo-light.svg" />
  <img src="./assets/vyora-logo-dark.svg" alt="VYORA Wordmark Logo" width="400" />
</picture>

# VYORA - Atmospheric Intelligence. Reimagined.

**Genuine 1°×1° Indian Monsoon Simulation & Counterfactual Intervention Engine.**  
*Offline CPU inference. Deterministic physics rollouts. Zero runtime downloads.*

<br />

[![Python 3.12](https://img.shields.io/badge/Python-3.12-0A1628.svg?style=for-the-badge&logo=python&logoColor=62F5FF)](https://www.python.org/)
[![PyTorch CPU](https://img.shields.io/badge/PyTorch-CPU_Only-0A1628.svg?style=for-the-badge&logo=pytorch&logoColor=62F5FF)](https://pytorch.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-serve.py-0A1628.svg?style=for-the-badge&logo=fastapi&logoColor=62F5FF)](serve.py)
[![Model](https://img.shields.io/badge/Model-MonsoonResCNN--1.0.0-0E7490.svg?style=for-the-badge)](checkpoints/model.pt)
[![Offline Ready](https://img.shields.io/badge/Runtime-100%25_Offline-0E8A16.svg?style=for-the-badge)](artifacts/manifest.json)
[![Science Tests](https://img.shields.io/badge/Science_Tests-110_Passed-0E8A16.svg?style=for-the-badge)](tests/science/)

<br />

[Overview](#-overview) •
[Track 2 Compliance](#-track-2-judge--sandbox-compliance) •
[Architecture](#-system-architecture) •
[Quick Start](#-quick-start) •
[API Contract](#-api-contract) •
[Scientific Evidence](#-scientific-evidence--benchmarks) •
[Documentation](#-documentation-index)

</div>

---

<div align="center">
  <h2>Overview</h2>
</div>

**VYORA** is a self-contained, offline daily Indian monsoon digital twin built around a trained residual convolutional neural network (`MonsoonResCNN-1.0.0`, C3-A) operating on a `32 × 36` (`1° × 1°`, `6.5°N–37.5°N`, `65.5°E–100.5°E`) atmospheric grid.

Given a 3-day physical history and day-of-year phase, VYORA autoregressively forecasts 1 to 14 daily steps across six physical variables (`t2m`, `tp`, `u10`, `v10`, `msl`, `tcwv`) and supports single-step initial-condition counterfactual perturbations (`delta_physical`) to probe regional monsoon sensitivity.

### Core Capabilities

| Capability | Description |
| --- | --- |
| **Genuine Trained Inference** | Serves real `MonsoonResCNN-1.0.0` weights (`checkpoints/model.pt`) with SHA-256 manifest verification — never a persistence placeholder. |
| **100% Offline Execution** | Weights (`checkpoints/model.pt`), static fields (`artifacts/static.npz`), and normalization transforms (`artifacts/transforms.json`) are committed directly as plain Git binaries with zero network calls at runtime. |
| **Sub-50 ms CPU Rollouts** | Direct `ClimateEngine.rollout()` completes 10-day forecasts in `22.06 ms` p50 (`30.65 ms` p50 for 14 days) with `4` PyTorch threads and `212.95 MiB` peak RSS. |
| **Counterfactual Shock Engine** | Evaluates localized thermal, moisture, pressure, and wind-stall perturbations on `history[-1]` with exact `delta=None == delta=0` null consistency. |
| **Interactive Explorer & Replay** | Local dashboard (`dashboard.serve_dashboard`) with geospatial overlays, domain playbooks, replay integrity verification, and live Model Evidence diagnostics. |

---

<div align="center">
  <h2>Track 2 Judge & Sandbox Compliance</h2>
</div>

Fresh execution checks and a constrained Linux rehearsal are recorded below. The separate PDF is prepared; portal submission, deadline confirmation and hidden qualification remain separate actions. See the [complete compliance audit](docs/submission/TRACK2_COMPLIANCE_AUDIT.md).

| Requirement | Status | Implementation / Evidence |
| --- | --- | --- |
| **Root `serve.py` Entrypoint** | ✅ Verified | [`serve.py`](serve.py) sits at the repository root (`python serve.py --port 8000`) and loads `MonsoonResCNN-1.0.0` via [`inference/engine.py`](inference/engine.py). |
| **API Contract Endpoints** | ✅ Verified | Implements `POST /health` (and `GET /health`), `POST /simulate`, and `GET /metadata` matching the official contract. |
| **Plain Git Weights (No LFS)** | ✅ Verified | `checkpoints/model.pt` is committed directly as a binary file ([`.gitattributes`](.gitattributes): `*.pt binary`, no `filter=lfs`). |
| **Offline / Zero Downloads** | ✅ Verified | All model weights, static fields, and transforms load locally from `checkpoints/` with SHA-256 integrity checks. |
| **CPU / Memory Sandbox Budget** | ✅ Constrained Linux pass | Four-CPU quota, strict 6 GB cap, network none, read-only repo, no GPU. Eleven 10-day HTTP calls: max `0.388226 s`; peak container memory `934 MiB`. Linux amd64 emulated on Apple Silicon; [actual evidence](reports/platform/track2-guidelines-20261127/final_linux_summary.json). A supplementary eight-call sample/shock probe stayed under `0.342 s`; these are not hidden-window timings. |
| **2-Page Brief PDF** | ✅ Prepared | [Download the separate submission PDF](docs/submission/Monsoon_Twin_Brief.pdf). Two pages rendered and verified; upload it separately before the organizer deadline. |

---

<div align="center">
  <h2>System Architecture</h2>
</div>

```mermaid
flowchart LR
    Client["Validator / Client<br/>(HTTP JSON)"] -->|POST /health, POST /simulate| Serve["serve.py<br/>(Root FastAPI Engine)"]
    Serve -->|Validates contracts| Contracts["contracts/<br/>Schemas & Bounds"]
    Serve -->|Single-flight inference| Engine["inference/<br/>MonsoonResCNN-1.0.0"]
    Engine -->|SHA-256 verified load| Weights["checkpoints/<br/>model.pt, static.npz, transforms.json"]
    Dashboard["dashboard/serve_dashboard.py<br/>(Port 8080 Explorer UI)"] -->|Proxies simulation| Serve
    Dashboard -->|Serves evidence| Reports["reports/science/<br/>Val, Shock & CPU JSONs"]
```

### Repository Structure

| Path | Role |
| --- | --- |
| [`serve.py`](serve.py) | Root production FastAPI server (`POST /health`, `POST /simulate`, `GET /metadata`) with bounded admission & float32 wire validation |
| [`inference/`](inference/) | `ClimateEngine` implementation, `MonsoonResCNN` architecture, physical transforms, and SHA-256 checkpoint loader |
| [`checkpoints/`](checkpoints/) | Frozen `MonsoonResCNN-1.0.0` weights (`model.pt`) |
| [`artifacts/`](artifacts/) | `static.npz`, `transforms.json`, and `manifest.json` |
| [`contracts/`](contracts/) | Strict input/output/grid/unit contracts and JSON schemas (`scientific_report.json`) |
| [`evaluation/`](evaluation/) | Official V4-B shock causality pipeline (`shocks.py`) and counterfactual use-case sensitivity pipeline (`use_case_shocks.py`) |
| [`impacts/`](impacts/) | Downstream rainfall & soil-water bucket proxy calculations |
| [`dashboard/`](dashboard/) & [`product_api/`](product_api/) | Local Explorer web UI, replay integrity service, and `/api/science-report` endpoint |
| [`tests/`](tests/) | `110` science regression/stability tests (`tests/science/`) plus platform & end-to-end suites |
| [`docs/`](docs/) & [`reports/`](reports/) | Scientific benchmarks, CPU profiling, domain guardrails, and submission brief |

---

<div align="center">
  <h2>Quick Start</h2>
</div>

> **Prerequisites:** Python `3.11+` (`3.12` tested reference). No GPU or internet connection required at runtime.

### 1. Install Dependencies & Start the Official Server

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows:     .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# Start the root benchmark API server (port 8000)
python serve.py --port 8000
```

### 2. Run the Official Kit Validator

In a second terminal (from the environment where the organizer kit `monsoon_r1` is installed):

```bash
python -m monsoon_r1.schema_validator http://localhost:8000
```

### 3. Launch the Local Explorer UI (Optional)

In a separate terminal using the same project environment:

```bash
python -m dashboard.serve_dashboard --host 127.0.0.1 --port 8080 --simulation-url http://127.0.0.1:8000
```

Open **`http://127.0.0.1:8080`** to run 14-day interactive rollouts, test perturbation presets, and inspect the **Model Evidence** tab.

---

<div align="center">
  <h2>API Contract</h2>
</div>

| Endpoint | Method(s) | Purpose |
| --- | --- | --- |
| `/health` | `POST`, `GET` | Readiness probe returning `{"status": "ready", "model_name": "MonsoonResCNN-1.0.0"}` (`503` if unready). |
| `/simulate` | `POST` | Runs 1–14 day autoregressive rollout from 3-day physical history `(3, 6, 32, 36)`, `doy_sincos`, and optional physical `perturbation` tensor (the internal engine calls it `delta_physical`). |
| `/metadata` | `GET` | Returns grid coordinates, channel order (`t2m`, `tp`, `u10`, `v10`, `msl`, `tcwv`), units, `grid_hash`, and `model_hash`. |

---

<div align="center">
  <h2>Scientific Evidence & Benchmarks</h2>
</div>

### CPU Latency & Memory (`MonsoonResCNN-1.0.0`, 4 PyTorch Threads)

Measured directly via [`scripts/science/benchmark_c3a_cpu.py`](scripts/science/benchmark_c3a_cpu.py) on `demo_inputs/sample_initial_state.json` (`30` timed iterations after `5` warmups, `torch 2.15.0+cpu`, `torch_num_threads=4`):

| Horizon | Cold Load | p50 Latency | p95 Latency | Max Latency | Peak RSS |
| --- | --- | --- | --- | --- | --- |
| `steps = 10` | `11.36 ms` | `22.06 ms` | `23.11 ms` | `23.33 ms` | `212.95 MiB` |
| `steps = 14` | `11.36 ms` | `30.65 ms` | `32.31 ms` | `33.61 ms` | `212.95 MiB` |

> **Scope Note:** Direct `ClimateEngine.rollout()` timings exclude FastAPI/HTTP serialization overhead and were collected on a 28-CPU Windows 11 host with PyTorch capped to 4 threads. See [`docs/science/CPU_BENCHMARKS.md`](docs/science/CPU_BENCHMARKS.md) for full details.

Recorded full-validation limitations: day-8 skill is negative for temperature, rainfall and column moisture against the better baseline; Arabian shock propagation passes only 55/718 windows. The forecast-points diagnostic in the stored validation report is 9.635/45, not a hidden-score prediction. See the [audit](docs/submission/TRACK2_COMPLIANCE_AUDIT.md) for the complete counts and scope.

### Counterfactual Shock & Stability Verification

Evaluated via [`scripts/science/evaluate_use_case_shocks.py`](scripts/science/evaluate_use_case_shocks.py) on the `2011-07-03`–`2011-07-05` demo input and a `72`-window sampled subset (`window_stride=10`) of the `2018–2019` `val` split (`714` 14-day windows available; sealed `2020–2021` `test` split untouched):

- **All 14-day rollouts physically stable & finite:** `tp >= 0`, `tcwv >= 0`, `t2m` bounded, finite `msl`/`u10`/`v10`.
- **Exact Zero-Shock Equivalence:** `delta_physical = None` produces bit-identical 14-day outputs to an explicit zero tensor.
- **Explicit Heavy-Rain Metric Separation:** Separates `regional_mean_heavy_rain_days_shift` (`+0.4444` days on sampled `val`) from `grid_cell_heavy_rain_exceedances_shift` (`+9.125` cell-days on sampled `val`).
- **Scientific Guardrails:** Coarse `1° × 1°` outputs, single-frame initial-condition counterfactuals, `150 mm` soil-water bucket proxy, and `10 m` surface wind limitations are documented transparently in [`docs/science/USE_CASE_LIMITATIONS.md`](docs/science/USE_CASE_LIMITATIONS.md).

---

<div align="center">
  <h2>Verification & Testing</h2>
</div>

```bash
# 1. Static lint check
ruff check .

# 2. Full science regression & 14-day stability suite (110 tests)
pytest -v tests/science

# 3. Genuine engine smoke test (hashes, parity, null equivalence, nonzero shock)
python scripts/platform/smoke_real_engine.py

# 4. Release manifest integrity check
python scripts/platform/release_manifest.py generate --manifest /tmp/monsoon-release-check.json
python scripts/platform/release_manifest.py verify --manifest /tmp/monsoon-release-check.json
```

---

<div align="center">
  <h2>Documentation Index</h2>
</div>

| Document | Description |
| --- | --- |
| 📄 [**Submission Brief (2-page PDF)**](docs/submission/Monsoon_Twin_Brief.pdf) | 2-page technical brief for Track 2 review |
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
  <h2>License</h2>
</div>

Developed for **Track 2 — VYORA Offline Atmospheric Digital Twin**. See repository files for third-party dataset and model attribution in [`docs/submission/ATTRIBUTION.md`](docs/submission/ATTRIBUTION.md).

<div align="center">

**Simulate. Perturb. Verify.**

[⬆ Back to top](#top)

</div>
