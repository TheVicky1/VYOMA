"""Read-only technical verification and CPU benchmark for C6-A MultiScaleBranchResCNN."""

from __future__ import annotations

import json
from pathlib import Path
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


def _bench_model(
    model: torch.nn.Module,
    steps: int,
    warmup: int = 5,
    repeats: int = 30,
) -> dict[str, float]:
    model.eval()
    gen = torch.Generator().manual_seed(123)
    history = torch.randn(1, 3, 6, 33, 33, generator=gen)
    static = torch.randn(1, 2, 33, 33, generator=gen)
    phase = torch.randn(1, 2, generator=gen)

    def _run_once() -> None:
        cur = history.clone()
        with torch.no_grad():
            for _ in range(steps):
                nxt = model(cur, static, phase)
                if steps > 1:
                    cur = torch.cat([cur[:, 1:], nxt.unsqueeze(1)], dim=1)

    for _ in range(warmup):
        _run_once()

    latencies_ms: list[float] = []
    tracemalloc.start()
    for _ in range(repeats):
        t0 = time.perf_counter()
        _run_once()
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    arr = np.array(latencies_ms, dtype=np.float64)
    return {
        "steps": int(steps),
        "warmup": int(warmup),
        "repeats": int(repeats),
        "mean_ms": float(arr.mean()),
        "p95_ms": float(np.percentile(arr, 95)),
        "max_ms": float(arr.max()),
        "tracemalloc_peak_kb": float(peak_bytes / 1024.0),
    }


def _gridding_and_boundary_diagnostics(model: torch.nn.Module) -> dict[str, float]:
    """Compute untrained boundary-vs-interior ratio and checkerboard high-freq ratio."""
    model.eval()
    gen = torch.Generator().manual_seed(99)
    history = torch.randn(2, 3, 6, 33, 33, generator=gen)
    static = torch.randn(2, 2, 33, 33, generator=gen)
    phase = torch.randn(2, 2, generator=gen)
    with torch.no_grad():
        out = model(history, static, phase)
        delta = out - history[:, -1]

    # 3-cell border vs interior RMS of delta
    border_mask = torch.zeros(33, 33, dtype=torch.bool)
    border_mask[:3, :] = True
    border_mask[-3:, :] = True
    border_mask[:, :3] = True
    border_mask[:, -3:] = True
    border_rms = float(delta[:, :, border_mask].pow(2).mean().sqrt().item())
    interior_rms = float(delta[:, :, ~border_mask].pow(2).mean().sqrt().item())

    # Checkerboard / high-frequency ratio via 2D finite difference
    dx = delta[:, :, :, 1:] - delta[:, :, :, :-1]
    dy = delta[:, :, 1:, :] - delta[:, :, :-1, :]
    hf_energy = float((dx.pow(2).mean() + dy.pow(2).mean()).item())
    total_energy = float(delta.pow(2).mean().item()) + 1e-12
    return {
        "untrained_border_rms": border_rms,
        "untrained_interior_rms": interior_rms,
        "untrained_border_interior_ratio": border_rms / (interior_rms + 1e-12),
        "untrained_hf_total_energy_ratio": hf_energy / total_energy,
    }


def _erf_support_profile(model: torch.nn.Module) -> dict[str, object]:
    """Measure exact untrained impulse-response support on a 45x45 grid."""
    model.eval()
    gen = torch.Generator().manual_seed(7)
    history = torch.randn(1, 3, 6, 45, 45, generator=gen)
    static = torch.randn(1, 2, 45, 45, generator=gen)
    phase = torch.randn(1, 2, generator=gen)
    perturbed = history.clone()
    perturbed[0, -1, 0, 22, 22] += 1.0
    with torch.no_grad():
        diff = (model(perturbed, static, phase) - model(history, static, phase)).abs()
        max_diff_map = diff.max(dim=1).values.squeeze(0)

    nonzero_coords = torch.nonzero(max_diff_map > 0.0, as_tuple=False)
    chebyshev_dists = (nonzero_coords - 22).abs().max(dim=1).values
    max_radius = int(chebyshev_dists.max().item()) if len(chebyshev_dists) > 0 else 0
    return {
        "grid_size": "45x45",
        "center": [22, 22],
        "max_nonzero_chebyshev_radius": max_radius,
        "effective_rf_diameter": 2 * max_radius + 1,
        "zero_beyond_radius": bool((max_diff_map[22, 22 + max_radius + 1] == 0.0).item())
        if 22 + max_radius + 1 < 45
        else True,
    }


def main() -> None:
    torch.manual_seed(0)
    baseline = MonsoonResCNN()
    candidate = MultiScaleBranchResCNN()

    base_params = sum(p.numel() for p in baseline.parameters())
    cand_params = sum(p.numel() for p in candidate.parameters())

    ckpt_incompat_error = None
    ckpt_path = ROOT / "checkpoints" / "model.pt"
    if ckpt_path.exists():
        payload = torch.load(ckpt_path, map_location="cpu", weights_only=True)
        sd = payload["model_state_dict"] if "model_state_dict" in payload else payload
        try:
            candidate.load_state_dict(sd, strict=True)
        except RuntimeError as exc:
            ckpt_incompat_error = str(exc).splitlines()[0]

    arch_metrics = {
        "note": "All dynamic diagnostics below are UNTRAINED random-init verification metrics.",
        "baseline": {
            "class_name": "MonsoonResCNN",
            "trainable_params": base_params,
            "conv2d_layers": sum(1 for m in baseline.modules() if isinstance(m, torch.nn.Conv2d)),
            "theoretical_rf": "21x21 (radius 10)",
            "empirical_untrained_rf": _erf_support_profile(baseline),
            "untrained_diagnostics": _gridding_and_boundary_diagnostics(baseline),
        },
        "candidate_c6a": {
            "class_name": "MultiScaleBranchResCNN",
            "trainable_params": cand_params,
            "param_overhead_pct": ((cand_params - base_params) / base_params) * 100.0,
            "conv2d_layers": sum(1 for m in candidate.modules() if isinstance(m, torch.nn.Conv2d)),
            "theoretical_rf_large_path": "37x37 (radius 18)",
            "theoretical_rf_local_path": "21x21 (radius 10)",
            "empirical_untrained_rf": _erf_support_profile(candidate),
            "untrained_diagnostics": _gridding_and_boundary_diagnostics(candidate),
            "c3a_checkpoint_strict_load_error": ckpt_incompat_error,
        },
    }

    cpu_benchmark = {
        "torch_version": torch.__version__,
        "torch_num_threads": torch.get_num_threads(),
        "input_shape": [1, 3, 6, 33, 33],
        "baseline_1step": _bench_model(baseline, steps=1),
        "candidate_1step": _bench_model(candidate, steps=1),
        "baseline_10step": _bench_model(baseline, steps=10),
        "candidate_10step": _bench_model(candidate, steps=10),
    }

    out_dir = ROOT / "reports" / "science"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "c6a_architecture_metrics.json").write_text(
        json.dumps(arch_metrics, indent=2), encoding="utf-8"
    )
    (out_dir / "c6a_cpu_benchmark.json").write_text(
        json.dumps(cpu_benchmark, indent=2), encoding="utf-8"
    )
    print(json.dumps({"arch_metrics": arch_metrics, "cpu_benchmark": cpu_benchmark}, indent=2))


if __name__ == "__main__":
    main()

