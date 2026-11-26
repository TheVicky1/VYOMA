# One-Command Linux Docker Rehearsal (For Harshita)

This folder runs our production **C3-A (`MonsoonResCNN-1.0.0`)** `serve.py` inside a strict, offline Linux container (`4` CPUs, `6 GB` RAM, read-only repo, `--network none`, UID `10001`) with the official schema validator and repository scanner pre-installed.

> **Important:** This is for rehearsal/verification only. Hackathon organizers still launch root `serve.py` directly.

---

## 1. Initial Setup (macOS)
1. Install **Docker Desktop for Mac** and open it.
2. **MacBook Memory Check (Important):** Open Docker Desktop → **Settings → Resources** and set **Memory limit to at least `8 GB`** (`>= 8 GB` recommended). A `6 GB` container plus Linux VM overhead will fail if Docker Desktop only has 4–6 GB allocated.
   - *Apple Silicon (M1/M2/M3/M4):* The script automatically runs `linux/amd64` via Rosetta/QEMU emulation to match the target deployment architecture. Emulated timings on Apple Silicon will be slower than native x86_64.
3. Verify Docker is running in Terminal:
   ```bash
   docker version
   docker info
   ```
4. Pull the latest repository and navigate to `DevForge/`:
   - **After PR merge into `main` (preferred final handoff):**
     ```bash
     git fetch origin
     git checkout main
     git pull origin main
     ```
   - **Before PR merge (testing directly from `feat/vicky-science`):**
     ```bash
     git fetch origin
     git checkout feat/vicky-science
     git pull origin feat/vicky-science
     ```

---

## 2. Run the Rehearsal (One Command)
From the `DevForge/` repository root:

- **macOS (Apple Silicon & Intel — builds locally):**
  ```bash
  bash scripts/platform/linux/run-macos.sh
  ```
- **macOS using optional prebuilt GHCR image (if published for a commit SHA):**
  ```bash
  MONSOON_REHEARSAL_IMAGE=ghcr.io/thevicky1/devforge-rehearsal:<commit-sha> bash scripts/platform/linux/run-macos.sh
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
Every run (build failure, OOM, runtime failure, or pass) saves its complete evidence bundle to:
```text
reports/platform/linux-runs/<run-id>/
```
Containing:
- `summary.json`, `server.log`, `official_validator.txt`, `official_repo_scan.json`
- `pip_check.txt`, `packages.txt`, `container-state.json`, `container-limits.json`, `container-logs.txt`
- `build.log`, `image-id.txt`, `source-commit.txt`, `source-status.txt`, `host-info.json`
- `build-error.txt` or `error.txt` (if failed)

**Pass criteria enforced by the launcher:** `container_exit_code == 0`, `summary.json` has `"passed": true`, and `container-state.json` has `"OOMKilled": false`.

Share the entire `reports/platform/linux-runs/<run-id>/` folder with Vicky.
