"""Launch V4-C2 Candidate C2 training exclusively on CUDA GPU."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import torch
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from training.train import train_and_export  # noqa: E402


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    if not torch.cuda.is_available():
        print("ERROR: CUDA is required for C2 training; refusing CPU fallback.", file=sys.stderr)
        return 1

    h1_sha = _sha256(REPO_ROOT / "checkpoints" / "model.pt")
    c1_sha = _sha256(REPO_ROOT / "checkpoints" / "candidates" / "c1" / "model.pt")
    print(f"Preflight H1={h1_sha}")
    print(f"Preflight C1={c1_sha}")

    torch.cuda.reset_peak_memory_stats()
    data_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "data.yaml").read_text(encoding="utf-8"))
    model_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "model.yaml").read_text(encoding="utf-8"))
    c2_path = REPO_ROOT / "configs" / "ml" / "c2.yaml"
    c2_cfg = yaml.safe_load(c2_path.read_text(encoding="utf-8"))

    out_cfg = c2_cfg["output"]
    summary = train_and_export(
        repo_root=REPO_ROOT,
        data_cfg=data_cfg,
        model_cfg=model_cfg,
        train_cfg=c2_cfg,
        checkpoint_out_dir=REPO_ROOT / out_cfg["checkpoint_dir"],
        artifacts_out_dir=REPO_ROOT / out_cfg["artifacts_dir"],
        export_demo=False,
        device="cuda",
    )
    summary["gpu_name"] = torch.cuda.get_device_name(0)
    summary["cuda_version"] = torch.version.cuda
    summary["torch_version"] = torch.__version__
    summary["provenance"] = {
        "c2_config_sha256": _sha256(c2_path),
        "train_py_sha256": _sha256(REPO_ROOT / "training" / "train.py"),
        "losses_py_sha256": _sha256(REPO_ROOT / "training" / "losses.py"),
        "h1_preserved_sha256": h1_sha,
        "c1_preserved_sha256": c1_sha,
        "note": "C2 changes both channel_weights ([1.3,1.0,1.0,1.0,1.0,1.15]) and linear step_weighting plus h=8/10 budget; do not attribute gains to a single factor.",
    }

    log_path = REPO_ROOT / "reports" / "science" / "c2_training_log.json"
    log_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"C2 training complete on {summary['gpu_name']} in {summary['elapsed_seconds']}s | "
        f"best_val={summary['best_val_loss']} | peak_vram={summary['peak_vram_mb']} MB | "
        f"ckpt_sha256={summary['checkpoint_sha256']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

