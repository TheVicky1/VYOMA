# One-Command Linux Docker Rehearsal (For Harshita)

This folder runs our production **C3-A (`MonsoonResCNN-1.0.0`)** `serve.py` inside a strict, offline Linux container (`4` CPUs, `6 GB` RAM, read-only repo, `--network none`, UID `10001`) with the official schema validator and repository scanner pre-installed.

> **Important:** This is for rehearsal/verification only. Hackathon organizers still launch root `serve.py` directly.

---

## 1. Initial Setup (macOS)
1. Install **Docker Desktop for Mac** and open it.
2. **MacBook Memory Check (Important):** Open Docker Desktop → **Settings → Resources** and set **Memory limit to at least `8 GB`** (or `8+ GB` if your MacBook has 16 GB+ RAM). A `6 GB` container plus Linux VM overhead will fail if Docker Desktop only has 4–6 GB allocated.
   - *Apple Silicon (M1/M2/M3/M4):* The script automatically runs `linux/amd64` via Rosetta/QEMU emulation to match the target deployment architecture. Emulated timings on Apple Silicon will be slower than native x86_64.
3. Verify Docker is running in Terminal:
   ```bash
   docker version
   docker info
   ```
4. Pull the latest repository and navigate to the repo root (`DevForge/`):
   ```bash
   git pull origin main
   ```

---

## 2. Run the Rehearsal (One Command)
From the `DevForge/` repository root:

- **macOS (Apple Silicon & Intel):**
  ```bash
  bash scripts/platform/linux/run-macos.sh
  ```
- **Linux:**
  ```bash
  bash scripts/platform/linux/run-linux.sh
  ```
- **Windows (PowerShell + Docker Desktop WSL2):**
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts/platform/linux/run-windows.ps1
  ```

---

## 3. After Execution — What to Send Vicky
Every run (pass or fail) saves its complete evidence bundle to:
```text
reports/platform/linux-runs/<run-id>/
```
Containing:
- `summary.json`, `server.log`, `official_validator.txt`, `official_repo_scan.json`
- `pip_check.txt`, `packages.txt`, `container-state.json`, `container-limits.json`
- `image-id.txt`, `source-commit.txt`, `source-status.txt`, `host-info.json`, and `error.txt` (if failed)

Zip or share that entire `reports/platform/linux-runs/<run-id>/` folder with Vicky.
