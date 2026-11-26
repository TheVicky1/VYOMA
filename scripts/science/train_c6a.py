"""Launch isolated, deterministic C6-A MultiScaleBranchResCNN training on CUDA GPU."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import pandas as pd
import torch
import xarray as xr
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data_tools.splits import assign_split_indices, parse_split_specs  # noqa: E402
from training.train import build_training_model, train_and_export  # noqa: E402

PROTECTED_HASHES = {
    "C3-A_H1": ("checkpoints/model.pt", "502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8"),
    "C5-A": ("checkpoints/candidates/c5/c5a_retry/model.pt", "35d2a35c0b98f0c53d884546d975616ccc7c1f47929391a16d3b3684f48e51e9"),
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run or resume C6-A GPU training with strict safety checks")
    parser.add_argument("--config", default="configs/ml/c6a.yaml")
    parser.add_argument("--resume", default=None, help="Optional resume checkpoint path")
    args = parser.parse_args()

    if not torch.cuda.is_available():
        print("ERROR: CUDA is required for C6-A training; refusing CPU fallback.", file=sys.stderr)
        return 1

    gpu_name = torch.cuda.get_device_name(0)
    print(f"GPU verified: {gpu_name} | torch={torch.__version__} | cuda={torch.version.cuda}", flush=True)

    verified_protected: dict[str, str] = {}
    for label, (rel_path, expected_sha) in PROTECTED_HASHES.items():
        actual_sha = _sha256(REPO_ROOT / rel_path)
        if actual_sha != expected_sha:
            raise RuntimeError(f"Protected {label} hash mismatch! expected={expected_sha} actual={actual_sha}")
        verified_protected[label] = actual_sha
        print(f"Preflight {label}={actual_sha} (OK)", flush=True)

    cfg_path = (REPO_ROOT / args.config).resolve()
    c6a_cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    out_cfg = c6a_cfg["output"]
    ckpt_dir = (REPO_ROOT / out_cfg["checkpoint_dir"]).resolve()
    art_dir = (REPO_ROOT / out_cfg["artifacts_dir"]).resolve()
    if (ckpt_dir / "model.pt").exists() or (art_dir / "manifest.json").exists():
        raise RuntimeError(f"Refusing to overwrite existing final C6-A artifact in {ckpt_dir} / {art_dir}")

    model_cfg = yaml.safe_load((REPO_ROOT / c6a_cfg["model_config"]).read_text(encoding="utf-8"))
    model = build_training_model(model_cfg)
    param_count = sum(p.numel() for p in model.parameters())
    print(f"Architecture verified: {type(model).__name__} | parameters={param_count}", flush=True)

    resume_path = (REPO_ROOT / args.resume).resolve() if args.resume else None
    resume_sha = None
    if resume_path is not None:
        if not resume_path.is_file():
            raise FileNotFoundError(f"Resume checkpoint not found: {resume_path}")
        resume_sha = _sha256(resume_path)
        print(f"Resuming from: {resume_path} | sha256={resume_sha}", flush=True)

    data_cfg = yaml.safe_load((REPO_ROOT / c6a_cfg["data_config"]).read_text(encoding="utf-8"))
    ds_cfg = data_cfg["dataset"]
    nc_path = (REPO_ROOT / ds_cfg["external_data_dir"] / ds_cfg["nc_filename"]).resolve()
    with xr.open_dataset(nc_path) as ds:
        dates = pd.to_datetime(ds["time"].values).normalize()
    split_indices = assign_split_indices(dates, parse_split_specs(data_cfg["splits"]))
    print(
        f"Split sizes (disjoint): train={len(split_indices['train'])}, "
        f"val={len(split_indices['val'])}, test_sealed={len(split_indices['test'])}",
        flush=True,
    )

    torch.cuda.reset_peak_memory_stats()
    summary = train_and_export(
        repo_root=REPO_ROOT,
        data_cfg=data_cfg,
        model_cfg=model_cfg,
        train_cfg=c6a_cfg,
        checkpoint_out_dir=ckpt_dir,
        artifacts_out_dir=art_dir,
        export_demo=False,
        device="cuda",
        resume_checkpoint_path=resume_path,
    )
    summary.update(
        {
            "candidate_id": c6a_cfg["candidate_id"],
            "gpu_name": gpu_name,
            "cuda_version": torch.version.cuda,
            "torch_version": torch.__version__,
            "resume_checkpoint_path": str(resume_path) if resume_path else None,
            "resume_checkpoint_sha256": resume_sha,
            "protected_hashes_verified": verified_protected,
        }
    )
    log_path = REPO_ROOT / "reports" / "science" / "c6a_training_log.json"
    log_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(
        f"C6-A training complete! best_val_loss={summary['best_val_loss']} "
        f"elapsed_s={summary['elapsed_seconds']} peak_vram_mb={summary['peak_vram_mb']} "
        f"ckpt_sha256={summary['checkpoint_sha256']}",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

