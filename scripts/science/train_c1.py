"""Launch V4-C Candidate C1 training exclusively on CUDA GPU."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import torch
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from training.train import train_and_export  # noqa: E402


def main() -> int:
    if not torch.cuda.is_available():
        print("ERROR: CUDA is required for C1 training; refusing CPU fallback.", file=sys.stderr)
        return 1

    torch.cuda.reset_peak_memory_stats()
    data_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "data.yaml").read_text(encoding="utf-8"))
    model_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "model.yaml").read_text(encoding="utf-8"))
    c1_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "c1.yaml").read_text(encoding="utf-8"))

    out_cfg = c1_cfg["output"]
    summary = train_and_export(
        repo_root=REPO_ROOT,
        data_cfg=data_cfg,
        model_cfg=model_cfg,
        train_cfg=c1_cfg,
        checkpoint_out_dir=REPO_ROOT / out_cfg["checkpoint_dir"],
        artifacts_out_dir=REPO_ROOT / out_cfg["artifacts_dir"],
        export_demo=False,
        device="cuda",
    )
    summary["gpu_name"] = torch.cuda.get_device_name(0)
    summary["cuda_version"] = torch.version.cuda
    summary["torch_version"] = torch.__version__

    log_path = REPO_ROOT / "reports" / "science" / "c1_training_log.json"
    log_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"C1 training complete on {summary['gpu_name']} in {summary['elapsed_seconds']}s | "
        f"best_val={summary['best_val_loss']} | peak_vram={summary['peak_vram_mb']} MB | "
        f"ckpt_sha256={summary['checkpoint_sha256']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

