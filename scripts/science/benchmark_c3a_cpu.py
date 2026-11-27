"""Profile direct ClimateEngine.rollout() CPU latency and peak RSS for 10-day and 14-day horizons."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import platform
import sys
import time

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inference.engine import load_engine  # noqa: E402


def _get_peak_rss_bytes() -> int | None:
    if os.name == "nt":
        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        pmc = PROCESS_MEMORY_COUNTERS()
        pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        k32.K32GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS), wintypes.DWORD]
        k32.K32GetProcessMemoryInfo.restype = wintypes.BOOL
        handle = k32.GetCurrentProcess()
        if k32.K32GetProcessMemoryInfo(handle, ctypes.byref(pmc), pmc.cb):
            return int(pmc.PeakWorkingSetSize)
    status = Path("/proc/self/status")
    if status.is_file():
        for line in status.read_text(encoding="utf-8").splitlines():
            if line.startswith("VmHWM:"):
                return int(line.split()[1]) * 1024
    return None


def _summarize(samples_ms: list[float]) -> dict[str, object]:
    arr = np.asarray(samples_ms, dtype=np.float64)
    return {
        "samples": int(arr.size),
        "p50_ms": float(np.percentile(arr, 50)),
        "p95_ms": float(np.percentile(arr, 95)),
        "max_ms": float(arr.max()),
        "mean_ms": float(arr.mean()),
        "min_ms": float(arr.min()),
    }


def main() -> int:
    torch.set_num_threads(4)
    torch.set_num_interop_threads(1)

    t_load0 = time.perf_counter_ns()
    engine = load_engine(ROOT / "artifacts", device="cpu")
    cold_load_ms = (time.perf_counter_ns() - t_load0) / 1e6

    demo = json.loads((ROOT / "demo_inputs" / "sample_initial_state.json").read_text(encoding="utf-8"))
    hist = np.asarray(demo["init_states"], dtype=np.float32)
    phase = [float(demo["doy_sincos"][0]), float(demo["doy_sincos"][1])]

    # Warmup
    for _ in range(3):
        engine.rollout(hist, phase, 10, None)

    results_by_horizon: dict[str, dict[str, object]] = {}
    for steps in (10, 14):
        samples_ms: list[float] = []
        for _ in range(30):
            t0 = time.perf_counter_ns()
            out = engine.rollout(hist, phase, steps, None)
            dt_ms = (time.perf_counter_ns() - t0) / 1e6
            if not np.isfinite(out).all():
                raise RuntimeError(f"Non-finite output during CPU benchmark at steps={steps}")
            samples_ms.append(dt_ms)
        results_by_horizon[f"steps_{steps}"] = _summarize(samples_ms)

    peak_rss = _get_peak_rss_bytes()
    report = {
        "scope": (
            "Direct ClimateEngine.rollout() CPU timings on local host; excludes HTTP serialization/network overhead "
            "and does not substitute for constrained 4-core/6-GB Linux Docker rehearsal."
        ),
        "model_name": engine.metadata()["model_name"],
        "checkpoint_hash": engine.metadata()["model_hash"],
        "hardware": {
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "logical_cpu_count": os.cpu_count(),
            "python_version": platform.python_version(),
            "torch_version": torch.__version__,
            "torch_num_threads": torch.get_num_threads(),
            "torch_num_interop_threads": torch.get_num_interop_threads(),
        },
        "cold_load_ms": float(cold_load_ms),
        "peak_rss_bytes": peak_rss,
        "peak_rss_mib": round(peak_rss / (1024 * 1024), 2) if peak_rss is not None else None,
        "horizons": results_by_horizon,
    }

    out_path = ROOT / "reports" / "science" / "c3a_cpu_benchmark.json"
    out_path.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
