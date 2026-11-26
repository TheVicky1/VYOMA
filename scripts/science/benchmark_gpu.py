"""Phase 2 GPU preflight benchmark across batch sizes 4, 8, 16, 32 and horizons 1..10."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import time

import numpy as np
import torch
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from models.transition import MonsoonResCNN  # noqa: E402
from training.losses import compute_step_loss  # noqa: E402


def main() -> int:
    if not torch.cuda.is_available():
        print("ERROR: CUDA is not available in this environment.", file=sys.stderr)
        return 1

    props = torch.cuda.get_device_properties(0)
    model_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "model.yaml").read_text(encoding="utf-8"))
    arch = model_cfg["architecture"]

    results: dict[str, dict[str, dict[str, float | bool]]] = {}
    for bsz in (4, 8, 16, 32):
        results[f"batch_{bsz}"] = {}
        for h in (1, 2, 4, 8, 10):
            torch.cuda.empty_cache()
            torch.cuda.reset_peak_memory_stats()

            model = MonsoonResCNN(
                history_days=int(arch["in_history_days"]),
                dynamic_channels=int(arch["dynamic_channels"]),
                static_channels=int(arch["static_channels"]),
                hidden_channels=int(arch["hidden_channels"]),
                num_blocks=int(arch["num_blocks"]),
            ).cuda()
            opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
            static_norm = torch.randn(2, 32, 36, device="cuda")
            hist = torch.randn(bsz, 3, 6, 32, 36, device="cuda")
            phase = torch.randn(bsz, 2, device="cuda")
            targets = torch.randn(bsz, h, 6, 32, 36, device="cuda")

            times_ms = []
            grad_finite = True
            for rep in range(4):
                torch.cuda.synchronize()
                t0 = time.perf_counter()
                opt.zero_grad(set_to_none=True)
                cur_hist = hist
                losses = []
                for k in range(h):
                    pred = model(cur_hist, static_norm, phase)
                    losses.append(compute_step_loss(pred, targets[:, k], w_tp_var=0.05))
                    cur_hist = torch.cat([cur_hist[:, 1:], pred.unsqueeze(1)], dim=1)
                loss = torch.stack(losses).mean()
                loss.backward()
                for p in model.parameters():
                    if p.grad is not None and not torch.isfinite(p.grad).all():
                        grad_finite = False
                opt.step()
                torch.cuda.synchronize()
                if rep > 0:
                    times_ms.append((time.perf_counter() - t0) * 1000.0)

            peak_alloc = torch.cuda.max_memory_allocated() / (1024 * 1024)
            peak_res = torch.cuda.max_memory_reserved() / (1024 * 1024)
            results[f"batch_{bsz}"][f"h_{h}"] = {
                "mean_step_ms": round(float(np.mean(times_ms)), 2),
                "peak_allocated_mb": round(peak_alloc, 2),
                "peak_reserved_mb": round(peak_res, 2),
                "gradients_finite": grad_finite,
            }

    doc = {
        "gpu_name": props.name,
        "total_vram_mb": round(props.total_memory / (1024 * 1024), 2),
        "cuda_version": torch.version.cuda,
        "torch_version": torch.__version__,
        "benchmarks": results,
    }
    out_path = REPO_ROOT / "reports" / "science" / "v4c_gpu_benchmark.json"
    out_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print(f"GPU benchmark complete: {props.name} ({doc['total_vram_mb']} MB), batch_32 h_10={results['batch_32']['h_10']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

