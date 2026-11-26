"""Measure representative forward/backward step timings and memory for V4-C C1 feasibility."""

from __future__ import annotations

import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import tracemalloc

import numpy as np
import torch
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from models.transition import MonsoonResCNN  # noqa: E402
from training.losses import compute_step_loss  # noqa: E402


def _nvidia_smi_info() -> str | None:
    try:
        proc = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except Exception:
        pass
    return None


def main() -> int:
    model_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "model.yaml").read_text(encoding="utf-8"))
    c1_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "c1.yaml").read_text(encoding="utf-8"))
    arch = model_cfg["architecture"]

    model = MonsoonResCNN(
        history_days=int(arch["in_history_days"]),
        dynamic_channels=int(arch["dynamic_channels"]),
        static_channels=int(arch["static_channels"]),
        hidden_channels=int(arch["hidden_channels"]),
        num_blocks=int(arch["num_blocks"]),
    )
    total_params = sum(p.numel() for p in model.parameters())
    batch_size = int(c1_cfg["batch_size"])

    static_norm = torch.randn(2, 32, 36)
    hist = torch.randn(batch_size, 3, 6, 32, 36)
    phase = torch.randn(batch_size, 2)
    optimizer = torch.optim.AdamW(model.parameters(), lr=float(c1_cfg["optimizer"]["learning_rate"]))

    horizons = [1, 2, 4, 8, 10]
    stage_epochs = {1: 6, 2: 4, 4: 4, 8: 4, 10: 4}
    train_samples = 4732  # conservative h=10/14 window count from V1 audit
    batches_per_epoch = int(np.ceil(train_samples / batch_size))

    profile_by_horizon: dict[str, dict[str, float | bool]] = {}
    total_est_seconds = 0.0

    for h in horizons:
        targets = torch.randn(batch_size, h, 6, 32, 36)
        step_times_ms: list[float] = []
        tracemalloc.start()
        grad_finite = True

        for rep in range(3):
            t0 = time.perf_counter()
            optimizer.zero_grad(set_to_none=True)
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
            optimizer.step()
            dt_ms = (time.perf_counter() - t0) * 1000.0
            if rep > 0:
                step_times_ms.append(dt_ms)

        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        mean_ms = float(np.mean(step_times_ms))
        epochs = stage_epochs[h]
        est_stage_sec = (mean_ms / 1000.0) * batches_per_epoch * epochs
        total_est_seconds += est_stage_sec

        profile_by_horizon[f"h_{h}"] = {
            "batch_size": batch_size,
            "mean_step_ms": round(mean_ms, 2),
            "throughput_samples_per_sec": round(batch_size / (mean_ms / 1000.0), 1),
            "tracemalloc_peak_mb": round(peak_bytes / (1024 * 1024), 3),
            "gradients_finite": grad_finite,
            "est_stage_minutes": round(est_stage_sec / 60.0, 2),
        }

    doc = {
        "hardware": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "torch": torch.__version__,
            "cuda_available_in_venv": torch.cuda.is_available(),
            "cpu_count": os.cpu_count(),
            "nvidia_smi": _nvidia_smi_info(),
        },
        "model": {
            "name": arch["name"],
            "total_params": total_params,
        },
        "assumptions": {
            "batch_size": batch_size,
            "train_samples_approx": train_samples,
            "batches_per_epoch": batches_per_epoch,
            "curriculum_epochs": stage_epochs,
            "note": "Measured on active CPU torch 2.15.0+cpu; RTX 4060 Laptop GPU (8188 MiB) is present on host if CUDA torch is installed in a dedicated training venv.",
        },
        "profile_by_horizon": profile_by_horizon,
        "estimated_total_cpu_minutes": round(total_est_seconds / 60.0, 2),
    }

    out_path = REPO_ROOT / "reports" / "science" / "v4c_compute_profile.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} (est_total_cpu_min={doc['estimated_total_cpu_minutes']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

