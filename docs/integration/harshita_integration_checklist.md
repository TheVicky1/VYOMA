# Harshita Frontend Integration Checklist

## 1. Backend Startup, Firewall & Cross-Device Connectivity
- [ ] **Choose your topology:**
  - **Cross-device development (Harshita's MacBook → Vicky's Windows laptop):** Use `http://10.0.2.162:8080` (or `http://<vicky-lan-ip>:8080`).
  - **Same-machine development (backend + frontend on the same laptop):** Use `http://127.0.0.1:8080`.
- [ ] **(Vicky, Windows — once in Administrator PowerShell)** Allow inbound TCP `8080` from the trusted local subnet (do not disable the firewall globally):
  ```powershell
  New-NetFirewallRule -DisplayName "Monsoon Twin Port 8080 (LAN)" -Direction Inbound -Protocol TCP -LocalPort 8080 -RemoteAddress LocalSubnet -Action Allow -Profile Any
  ```
- [ ] **(Vicky, Windows)** Start the Product Adapter Server bound to `--host 0.0.0.0` with restricted `MONSOON_CORS_ORIGINS` set to the actual frontend origin(s) (CORS is not a substitute for firewall protection):
  ```powershell
  $env:MONSOON_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
  ..\monsoon-validator-venv\Scripts\python.exe -m dashboard.serve_dashboard --host 0.0.0.0 --port 8080 --artifacts artifacts
  ```
  *(For same-machine local development only, omit `--host 0.0.0.0` so it binds safely to `127.0.0.1`.)*
- [ ] **(Harshita, MacBook)** Verify live cross-device reachability and CORS from the MacBook terminal before starting UI work:
  ```bash
  curl -i -H "Origin: http://localhost:5173" http://10.0.2.162:8080/api/metadata
  ```
  Confirm `HTTP/1.1 200 OK`, `access-control-allow-origin: http://localhost:5173`, and `model.model_name === "MonsoonResCNN-1.0.0"`.

## 2. Core User Workflow
- [ ] **Metadata & Coordinates:** Load `grid.latitudes`, `grid.longitudes`, `channels`, `units`, and `presets` from `GET /api/metadata`.
- [ ] **Baseline (`Prime`):** Call `POST /api/inputs/demo` (or `POST /api/inputs/validate` for custom `[3, 6, 32, 36]` input) and store `prime_run.rollout`.
- [ ] **Intervention:** Call `POST /api/scenarios` with `preset_type` (`bay_warm_ocean`, `arabian_monsoon_stall`, `null`, or `custom`) and store `run.rollout`.
- [ ] **Comparison:** Call `POST /api/compare` with `{"alternate_id": "...", "prime_id": "prime"}` and render `difference_rollout` + `channel_stats`.
- [ ] **Regional Impacts:** Call `POST /api/impact/rainfall` with `compare_with_prime: true` and optional `region_bounds` to render daily rainfall timeseries, heavy/dry day counts, and `soil_water_proxy`.
- [ ] **Export:** Call `POST /api/scenarios/export` to download the signed JSON scenario bundle (`bundle_hash`).

## 3. UI/UX & Data Guardrails
- [ ] Flip latitude row index (`row 31 = 37.5°N` top, `row 0 = 6.5°N` bottom) on 2D map canvases.
- [ ] Convert `t2m` (`K -> °C`) and `msl` (`Pa -> hPa`) in display labels while keeping raw units accurate.
- [ ] Respect the 4-scenario limit (`prime` + 3 alternates) and surface `400` / `422` `detail` messages cleanly.
- [ ] Keep traffic on the trusted LAN (or `127.0.0.1` for local fallback) — never expose port `8080` publicly, and never point production UI to `C5-A` or `C6-A` artifacts.
