"""Eight-call contract rehearsal on ONE real training sample, not hidden skill evaluation."""

import json
import os
from pathlib import Path
import subprocess
import sys
import time

import numpy as np
import requests

sys.path.insert(0, "/sub")
from contracts.engine import validate_rollout
from monsoon_r1.scoring import causality_checks
from monsoon_r1.contract import BOX_BAY_OF_BENGAL, BOX_ARABIAN_SEA

out = Path("/tmp/rehearsal")
result = {"scope": __doc__, "passed": False, "requests": []}
server = None
try:
    fixture = json.loads(Path("/sub/demo_inputs/sample_initial_state.json").read_text())
    h = np.array(fixture["init_states"], dtype="float32")
    stats = json.loads(Path("/sub/reports/science/c3a_shock_benchmark.json").read_text())["shock_diagnostics"]
    std = np.array(stats["std_values"], dtype="float32")
    server = subprocess.Popen(
        [sys.executable, "/sub/serve.py", "--port", "8000"],
        env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    client = requests.Session()
    client.trust_env = False
    for _ in range(240):
        if server.poll() is not None:
            raise RuntimeError("Server exited before readiness")
        try:
            if client.post("http://127.0.0.1:8000/health", timeout=2).status_code == 200:
                break
        except requests.RequestException:
            pass
        time.sleep(0.5)
    else:
        raise RuntimeError("Readiness timeout")
    zero = np.zeros((6, 32, 36), dtype="float32")
    bay = zero.copy()
    arabian = zero.copy()
    bay[0, 2:14, 17:29] = 3
    bay[5, 2:14, 17:29] = 0.15 * h[-1, 5, 2:14, 17:29]
    arabian[2:4, 2:14, 0:10] = -0.4 * h[-1, 2:4, 2:14, 0:10]
    base = None
    for name, delta in [(f"repeated_baseline_{i + 1}", None) for i in range(5)] + [
        ("warm_ocean", bay),
        ("monsoon_stall", arabian),
        ("null", zero),
    ]:
        payload = {k: fixture[k] for k in ["init_states", "doy_sincos"]}
        payload.update(steps=10, perturbation=None if delta is None else delta.tolist())
        start = time.perf_counter()
        r = client.post("http://127.0.0.1:8000/simulate", json=payload, timeout=5, allow_redirects=False)
        r.raise_for_status()
        a = np.array(r.json()["rollout"], dtype="float32")
        validate_rollout(a, 10)
        elapsed = time.perf_counter() - start
        assert elapsed < 5 and len(r.content) < 80 * 1024**2
        record = {"name": name, "wall_s": elapsed, "bytes": len(r.content), "physical_valid": True}
        if base is None:
            base = a
        elif delta is None or name == "null":
            assert np.array_equal(base, a)
            record["exact_baseline_match"] = True
        else:
            assert np.any(base != a)
            box = BOX_BAY_OF_BENGAL if name == "warm_ocean" else BOX_ARABIAN_SEA
            record["causality"] = causality_checks(base, a, box, std)
        result["requests"].append(record)
    result["passed"] = True
except Exception as exc:
    result["error"] = str(exc)
finally:
    if server is not None:
        server.terminate()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.kill()
            server.wait()
    (out / "official_shock_probe.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
if not result["passed"]:
    raise SystemExit(1)
