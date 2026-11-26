> **Historical pre-merge instructions:** The current platform uses a separate official HTTP engine, explicit origins and isolated replay-capable contexts. Some commands and gap statements below are obsolete. Use [Post-training reconciliation](POST_TRAINING_RECONCILIATION.md) for current startup/API instructions.

# Multiverse of Monsoon — Cross-Device Setup & Integration Guide (Windows + macOS)

**Production Model:** `C3-A` (`MonsoonResCNN-1.0.0`, `checkpoints/model.pt`, `sha256: 502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`)  
**Primary Frontend Backend:** Product Adapter Server (`python -m dashboard.serve_dashboard`, port `8080`)  
**Network Requirement:** Both Vicky's Windows laptop and Harshita's MacBook must be on the **same trusted local network** (currently Wi-Fi `Create Impact 2`). Do **not** expose port `8080` to the public internet or configure router port forwarding.

---

## 1. Vicky — Windows Backend Setup (LAN Access)

### 1.1 Discover Windows LAN IPv4 Address
```powershell
Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias "Wi-Fi" | Select-Object InterfaceAlias, IPAddress, PrefixLength
```
Observed on `Create Impact 2` Wi-Fi: **`10.0.2.162`** (prefix `/20`). (Re-check if DHCP reassigns your IP.)

### 1.2 Allow Inbound TCP Port `8080` on Local Subnet (Administrator PowerShell)
Currently, Wi-Fi is on the `Public` profile (`BlockInbound`) and no port `8080` inbound rule exists. Run **once** in an **elevated (Run as Administrator)** PowerShell window (do **not** disable the Windows firewall globally):
```powershell
New-NetFirewallRule -DisplayName "Monsoon Twin Port 8080 (LAN)" `
  -Direction Inbound -Protocol TCP -LocalPort 8080 `
  -RemoteAddress LocalSubnet -Action Allow -Profile Any
```
*(To remove it after the hackathon: `Remove-NetFirewallRule -DisplayName "Monsoon Twin Port 8080 (LAN)"`.)*

### 1.3 Start the Product Adapter Server for LAN Sharing
The server defaults to `--host 127.0.0.1` (local-only). Pass `--host 0.0.0.0` explicitly for LAN access:
```powershell
..\monsoon-validator-venv\Scripts\python.exe -m dashboard.serve_dashboard --host 0.0.0.0 --port 8080 --artifacts artifacts
```
Optional restricted CORS (recommended if you want to lock down to specific origins instead of `*`):
```powershell
$env:MONSOON_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
..\monsoon-validator-venv\Scripts\python.exe -m dashboard.serve_dashboard --host 0.0.0.0 --port 8080 --artifacts artifacts
```

### 1.4 Verify Backend Readiness Locally
```powershell
Invoke-RestMethod http://10.0.2.162:8080/api/metadata | Select-Object -ExpandProperty model | Select-Object model_name, model_hash
```
Expected: `model_name = MonsoonResCNN-1.0.0`, `model_hash = 502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8`.

---

## 2. Harshita — macOS Frontend & Optional Local Backend Setup

### 2.1 Connecting to Vicky's Windows Backend over LAN
Configure your frontend API base URL (e.g. `.env.local` in Vite/React):
```bash
VITE_API_BASE_URL=http://10.0.2.162:8080
```
Test LAN connectivity and CORS from the MacBook terminal before starting the UI:
```bash
curl -i -H "Origin: http://localhost:5173" http://10.0.2.162:8080/api/metadata
```
You should see `HTTP/1.1 200 OK`, `access-control-allow-origin: *` (or your configured origin), and `MonsoonResCNN-1.0.0`.

### 2.2 Running the Backend Locally on macOS (Optional Fallback)
Do **not** copy the Windows `.venv` folder. From `DevForge/` on macOS (Python `>= 3.10` per `pyproject.toml`):
```bash
python3 -m venv ../monsoon-mac-venv
source ../monsoon-mac-venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e . torch
python -m dashboard.serve_dashboard --host 127.0.0.1 --port 8080 --artifacts artifacts
```
Then set `VITE_API_BASE_URL=http://127.0.0.1:8080`. Everything runs 100% offline on CPU using `checkpoints/model.pt` and `artifacts/` (zero external APIs).

### 2.3 Troubleshooting
| Symptom | Likely Cause | Fix |
|---|---|---|
| `Connection refused` | Server not running or bound to `127.0.0.1` | Start Vicky's server with `--host 0.0.0.0 --port 8080` |
| `Timeout` from MacBook | Windows Firewall blocking `8080` or different Wi-Fi/AP isolation | Run the `New-NetFirewallRule` command above; verify both devices are on `Create Impact 2` without client isolation |
| `CORS error` in browser | Wrong `MONSOON_CORS_ORIGINS` or calling `serve.py` (`:8000`) | Point frontend to port `8080` (`dashboard.serve_dashboard`), not `:8000` |
| `ModuleNotFoundError: product_api` | Ran `python dashboard/serve_dashboard.py` directly | Use `python -m dashboard.serve_dashboard` from repo root |

---

## 3. Frontend Integration Reference
- **Required API Sequence:** `GET /api/metadata` → `POST /api/inputs/demo` (or `/api/inputs/validate`) → `POST /api/scenarios` → `POST /api/compare` → `POST /api/impact/rainfall` → `POST /api/scenarios/export`.
- **State Caching:** `GET /api/scenarios` returns `rollout: null`. Cache `prime_run.rollout` and each alternate `run.rollout` (`[steps, 6, 32, 36]`) client-side.
- **Scenario Limits:** Max **4** active scenarios (`prime` + 3 alternates; 5th returns `400`). `custom` preset modifies **one** `channel_idx` (`0..5`) per scenario.
- **Map Orientation:** `latitudes[0] = 6.5°N` (South) to `latitudes[31] = 37.5°N` (North); flip row index vertically (`row 31` at top) for 2D map rendering.
- **Display Unit Conversions:**
  - `t2m` (index `0`): Kelvin → Celsius (`value - 273.15`)
  - `msl` (index `4`): Pascal → hPa (`value / 100.0`)
  - `tp` (`mm/day`, `>= 0.0`), `u10`/`v10` (`m/s`), `tcwv` (`kg/m^2`)

---

## 4. Verification Status Summary

### VERIFIED (Observed Live with Genuine C3-A)
- Safe default `--host 127.0.0.1` and explicit LAN `--host 0.0.0.0 --port 8080` binding on `10.0.2.162:8080`.
- CORS `OPTIONS` preflight (`200`, `access-control-allow-origin: *`, `access-control-allow-methods: GET, POST, OPTIONS`, no `allow_credentials: true`) and `GET`/`POST`/`400`/`422` readability from `Origin: http://localhost:5173`.
- All 8 Product Adapter endpoints (`metadata`, `inputs/demo`, `inputs/validate`, `scenarios` GET/POST, `compare`, `impact/rainfall`, `scenarios/export`), 4-scenario limit (`400`), and invalid input validation (`422`).
- `tests/platform` unittest suite passed (`Command exited with code 0`), `ruff check` passed, and C3-A `checkpoints/model.pt` SHA-256 unchanged (`502956977A1BCE67BE2C512B5886C8C907B439DD57F86CD0926345622A55DDE8`).

### NOT VERIFIED (No Second Physical Device / Non-Elevated Shell)
- **Actual MacBook → Windows LAN packet delivery:** Not tested because Harshita's MacBook was not present in this session.
- **Windows Firewall rule creation:** Non-elevated PowerShell received `Access is denied` querying/adding rules; Vicky must run the elevated `New-NetFirewallRule` command once before cross-device testing.
- **macOS local backend execution:** Instructions match `pyproject.toml` (`>=3.10`, `fastapi`, `uvicorn`, `numpy`, `pyyaml`, `httpx`, `torch`), not executed on a macOS host.

### NOT IMPLEMENTED (By Design)
- `GET /health` on port `8080` (use `GET /api/metadata`), `GET/DELETE /api/scenarios/{id}`, `POST /api/scenarios/import`, multi-user DB/sessions, multi-channel custom boxes, and live V4-A/V4-B diagnostics endpoints.

