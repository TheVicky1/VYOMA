# H1 Scientific Engine Integration Handoff (C3-A)

> **Owner:** Vicky (Science / Engine) → **Consumer:** Harshita (Platform / Product Integration)  
> **Branch:** `feat/vicky-science` (based on `origin/main` `b640aa6`)  
> **Scope:** H1 First Genuine Engine Integration (NOT H2 qualification)

---

## 1. Active H1 Artifact & Checkpoint Provenance

| Artifact | Path | SHA256 |
| --- | --- | --- |
| **Active H1 Checkpoint** (C3-A) | `checkpoints/model.pt` | `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8` |
| **Manifest** | `artifacts/manifest.json` | Portable `"checkpoint_path": "../checkpoints/model.pt"` |
| **Static Fields** | `artifacts/static.npz` | `fa31be8cea8b8dd3a6fa4ce7a680ce75efbee5b57c23c1375ef285cc519031bd` |
| **Transforms** | `artifacts/transforms.json` | `32b4b6fd5c09d96639e00ede1ea9537f6caf8da2b4cb6f7eca70602fb4d3fe68` |
| **Grid Hash** | `artifacts/manifest.json` (`grid_hash`) | `5842784dddf73ef669c0ba2e3947bf9bb5842015a9585871546e92127a40d39e` |
| **Preserved H0 Baseline** | `checkpoints/candidates/h0_baseline/model.pt` | `b27bcf19ee324ed5ba478bf7b929b65ed6579d920f21cea508f47e5c91c7fc9a` |
| **Preserved C3-A Source** | `checkpoints/candidates/c3/c3a/model.pt` | `502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8` |

---

## 2. Metadata Example (`engine.metadata()`)

```json
{
  "schema_version": "1.0.0",
  "model_name": "MonsoonResCNN-1.0.0",
  "model_hash": "502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8",
  "checkpoint_path": "../checkpoints/model.pt",
  "transform_version": "v1_train_zscore_log1p_tp",
  "grid_hash": "5842784dddf73ef669c0ba2e3947bf9bb5842015a9585871546e92127a40d39e",
  "channels": ["t2m", "tp", "u10", "v10", "msl", "tcwv"],
  "units": ["K", "mm/day", "m/s", "m/s", "Pa", "kg/m^2"],
  "context_steps": 3,
  "max_steps": 14
}
```

Verified `isinstance(engine, contracts.engine.ClimateEngine) == True` and `engine.metadata()["grid_hash"] == contracts.engine.GRID_HASH`.

---

## 3. Setup, Smoke-Test Commands & Actual Results

### Setup & Verification Commands
```powershell
# Lint
..\monsoon-venv\Scripts\python.exe -m ruff check .

# Science test suite
..\monsoon-venv\Scripts\python.exe -m pytest tests/science -v

# 10-step CPU smoke test
..\monsoon-venv\Scripts\python.exe -c "import json, pathlib, numpy as np; from inference.engine import load_engine; demo = json.loads(pathlib.Path('demo_inputs/sample_initial_state.json').read_text()); eng = load_engine('artifacts', device='cpu'); out = eng.rollout(np.asarray(demo['init_states'], dtype=np.float32), phase=demo['doy_sincos'], steps=10); print(out.shape, out.dtype, bool(np.isfinite(out).all()))"
```

### Actual Verification Results
- `ruff check .`: **All checks passed.**
- `pytest tests/science -v`: **45 passed** in `8.44s`.
- **Horizons `h=1, 10, 14`:**
  - `h=1`: `shape=(1, 6, 32, 36)`, `float32`, `finite=True`, `t2m=[271.29, 310.10] K`, `tp_min=0.0`, `tcwv_min=4.7021`
  - `h=10`: `shape=(10, 6, 32, 36)`, `float32`, `finite=True`, `t2m=[271.29, 311.38] K`, `tp_min=0.0`, `tcwv_min=4.5103`
  - `h=14`: `shape=(14, 6, 32, 36)`, `float32`, `finite=True`, `t2m=[271.29, 311.67] K`, `tp_min=0.0`, `tcwv_min=4.5103`
- **Null vs. zero shock:** `max_abs_diff = 0.0`.
- **Caller immutability & single delta application:** Verified (`max_diff = 0.0`).
- **Seasonal phase sensitivity:** Verified (`max_diff = 1680.90625` under opposite phase).
- **CPU Inference Timing (10-step rollout):** `mean=26.43 ms`, `median=27.18 ms`, `min=19.70 ms`, `max=32.10 ms` (2 warmup runs followed by 20 timed CPU runs on `demo_inputs/sample_initial_state.json`).

---

## 4. Integration Instructions for Harshita

1. Load the engine once at server startup (`serve.py`):
   ```python
   from inference.engine import load_engine
   engine = load_engine("artifacts", device="cpu")
   ```
2. Expose `engine.metadata()` via metadata/health endpoints without duplicating manifest fields.
3. Pass `delta_physical` directly to `engine.rollout(history_physical, phase, steps, delta_physical=delta)` — **do not** add `delta_physical` to `init_states` in HTTP/product code.
4. Use `demo_inputs/sample_initial_state.json` for `/simulate` smoke tests.

---

## 5. Known Scientific Limitations (H1 Scope Only)
- H1 smoke tests verify contract, CPU determinism, and physical bounds only; **they do not constitute H2 scientific qualification**.
- On `2018–2019` validation (`2020–2021` test remains sealed), C3-A shows negative Day-8/Day-10 `t2m` skill vs. climatology (`-0.1323 / -0.1792`) and lower Arabian Sea wind-stall `propagates` pass rate (`55/718`) than C1 (`104/718`). Formal H2 evaluation will be delivered separately.

