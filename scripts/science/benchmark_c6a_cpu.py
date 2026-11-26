"""Reproducible model-only 10-step CPU rollout benchmark (32x36 grid, alternating C3-A/C6-A)."""

from __future__ import annotations

import json
from pathlib import Path
import platform
import sys
import time
import tracemalloc

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from models.multiscale import MultiScaleBranchResCNN  # noqa: E402
from models.transition import MonsoonResCNN  # noqa: E402


def _rollout_10_steps(
    model: torch.nn.Module,
    history: torch.Tensor,
    static: torch.Tensor,
    phase: torch.Tensor,
) -> torch.Tensor:
    cur = history.clone()
    with torch.inference_mode():
        for _ in range(10):
            nxt = model(cur, static, phase)
            cur = torch.cat([cur[:, 1:], nxt.unsqueeze(1)], dim=1)
    return cur


def _summarize(samples_ms: list[float]) -> dict[str, object]:
    arr = np.array(samples_ms, dtype=np.float64)
    return {
        "raw_samples_ms": [round(float(x), 4) for x in samples_ms],
        "mean_ms": float(arr.mean()),
        "median_ms": float(np.median(arr)),
        "p95_ms": float(np.percentile(arr, 95)),
        "min_ms": float(arr.min()),
        "max_ms": float(arr.max()),
    }


def _measure_peak_alloc_kb(
    model: torch.nn.Module,
    history: torch.Tensor,
    static: torch.Tensor,
    phase: torch.Tensor,
) -> float:
    tracemalloc.start()
    _rollout_10_steps(model, history, static, phase)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return float(peak_bytes / 1024.0)


def main() -> None:
    warmup = 5
    repeats = 30
    torch.manual_seed(0)
    c3 = MonsoonResCNN().eval()
    c6 = MultiScaleBranchResCNN().eval()

    gen = torch.Generator().manual_seed(42)
    history = torch.randn(1, 3, 6, 32, 36, generator=gen)
    static = torch.randn(1, 2, 32, 36, generator=gen)
    phase = torch.randn(1, 2, generator=gen)

    for _ in range(warmup):
        _rollout_10_steps(c3, history, static, phase)
        _rollout_10_steps(c6, history, static, phase)

    c3_samples_ms: list[float] = []
    c6_samples_ms: list[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter_ns()
        _rollout_10_steps(c3, history, static, phase)
        c3_samples_ms.append((time.perf_counter_ns() - t0) / 1e6)

        t1 = time.perf_counter_ns()
        _rollout_10_steps(c6, history, static, phase)
        c6_samples_ms.append((time.perf_counter_ns() - t1) / 1e6)

    c3_summary = _summarize(c3_samples_ms)
    c6_summary = _summarize(c6_samples_ms)
    c3_summary["separate_tracemalloc_peak_kb"] = _measure_peak_alloc_kb(c3, history, static, phase)
    c6_summary["separate_tracemalloc_peak_kb"] = _measure_peak_alloc_kb(c6, history, static, phase)

    payload = {
        "scope": "Model-only 10-step CPU autoregressive rollout (not server-level request latency)",
        "environment": {
            "python_version": platform.python_version(),
            "torch_version": torch.__version__,
            "os": platform.platform(),
            "cpu_processor": platform.processor(),
            "torch_num_threads": torch.get_num_threads(),
            "torch_num_interop_threads": torch.get_num_interop_threads(),
        },
        "protocol": {
            "device": "cpu",
            "mode": "eval + torch.inference_mode",
            "timer": "time.perf_counter_ns",
            "tracemalloc_during_timing": False,
            "alternating_order": "C3 then C6 per repeat",
            "input_shapes": {
                "history": list(history.shape),
                "static": list(static.shape),
                "phase": list(phase.shape),
            },
            "steps": 10,
            "warmup": warmup,
            "repeats": repeats,
        },
        "c3a_monsoon_rescnn": c3_summary,
        "c6a_multiscale_branch_rescnn": c6_summary,
        "ratio_c6a_over_c3a_mean": float(c6_summary["mean_ms"] / c3_summary["mean_ms"]),
        "ratio_c6a_over_c3a_median": float(c6_summary["median_ms"] / c3_summary["median_ms"]),
    }

    out_path = ROOT / "reports" / "science" / "c6a_reproducible_cpu_benchmark.json"
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(
        json.dumps(
            {
                "c3a_mean_ms": c3_summary["mean_ms"],
                "c3a_median_ms": c3_summary["median_ms"],
                "c3a_p95_ms": c3_summary["p95_ms"],
                "c6a_mean_ms": c6_summary["mean_ms"],
                "c6a_median_ms": c6_summary["median_ms"],
                "c6a_p95_ms": c6_summary["p95_ms"],
                "ratio_mean": payload["ratio_c6a_over_c3a_mean"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

