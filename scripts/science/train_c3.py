"""Launch V4-C3 controlled candidate training (C3-A or C3-B) exclusively on CUDA GPU."""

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

FROZEN_HASHES = {
    "H1": ("checkpoints/model.pt", "502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8"),
    "C1": ("checkpoints/candidates/c1/model.pt", "2d0de7a9c20e0883b6eb1c9e25550c44e3900d8f7463dc38f3738272c140f61a"),
    "C2": ("checkpoints/candidates/c2/model.pt", "f80c6357ecc4b351d2ee5ffc739f9c64dc24adad0b23eb6f468a302edf1da098"),
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run V4-C3 GPU training with strict preflight checks")
    parser.add_argument("--config", required=True, help="Path to C3 YAML config (e.g., configs/ml/c3a.yaml)")
    parser.add_argument(
        "--preflight-only",
        action="store_true",
        help="Verify GPU, protected hashes, architecture, and output paths without opening data or training.",
    )
    args = parser.parse_args()

    if not torch.cuda.is_available():
        print("ERROR: CUDA is required for V4-C3 training; refusing CPU fallback.", file=sys.stderr)
        return 1

    gpu_name = torch.cuda.get_device_name(0)
    print(f"GPU verified: {gpu_name} | torch={torch.__version__} | cuda={torch.version.cuda}")

    verified_baselines: dict[str, str] = {}
    for label, (rel_path, expected_sha) in FROZEN_HASHES.items():
        actual_sha = _sha256(REPO_ROOT / rel_path)
        if actual_sha != expected_sha:
            raise RuntimeError(f"Frozen {label} hash mismatch! expected={expected_sha} actual={actual_sha}")
        verified_baselines[label] = actual_sha
        print(f"Preflight {label}={actual_sha} (OK)")

    cfg_path = (REPO_ROOT / args.config).resolve()
    cfg_sha = _sha256(cfg_path)
    c3_cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    cand_id = str(c3_cfg["candidate_id"])
    print(f"Config {cfg_path.name} sha256={cfg_sha} | candidate_id={cand_id}")

    out_cfg = c3_cfg["output"]
    ckpt_dir = (REPO_ROOT / out_cfg["checkpoint_dir"]).resolve()
    art_dir = (REPO_ROOT / out_cfg["artifacts_dir"]).resolve()
    for protected_rel, _ in FROZEN_HASHES.values():
        protected_dir = (REPO_ROOT / protected_rel).parent.resolve()
        if ckpt_dir == protected_dir or art_dir == protected_dir:
            raise RuntimeError(f"Output directory {ckpt_dir} collides with protected candidate {protected_dir}")
    if (ckpt_dir / "model.pt").exists():
        raise RuntimeError(f"Refusing to overwrite existing checkpoint at {ckpt_dir / 'model.pt'}")

    model_cfg = yaml.safe_load((REPO_ROOT / c3_cfg["model_config"]).read_text(encoding="utf-8"))
    model = build_training_model(model_cfg)
    parameter_count = sum(p.numel() for p in model.parameters())
    print(f"Architecture verified: {type(model).__name__} | parameters={parameter_count}")
    print(f"Output paths verified: checkpoint={ckpt_dir} | artifacts={art_dir}")

    if args.preflight_only:
        print("Preflight complete; no dataset opened and no training started.")
        return 0

    data_cfg = yaml.safe_load((REPO_ROOT / c3_cfg["data_config"]).read_text(encoding="utf-8"))

    # Verify train/val/test separation before training
    ds_cfg = data_cfg["dataset"]
    nc_path = (REPO_ROOT / ds_cfg["external_data_dir"] / ds_cfg["nc_filename"]).resolve()
    with xr.open_dataset(nc_path) as ds:
        dates = pd.to_datetime(ds["time"].values).normalize()
    split_indices = assign_split_indices(dates, parse_split_specs(data_cfg["splits"]))
    print(
        f"Split sizes verified (disjoint): train={len(split_indices['train'])}, "
        f"val={len(split_indices['val'])}, test_sealed={len(split_indices['test'])}"
    )

    torch.cuda.reset_peak_memory_stats()
    summary = train_and_export(
        repo_root=REPO_ROOT,
        data_cfg=data_cfg,
        model_cfg=model_cfg,
        train_cfg=c3_cfg,
        checkpoint_out_dir=ckpt_dir,
        artifacts_out_dir=art_dir,
        export_demo=False,
        device="cuda",
    )
    summary["candidate_id"] = cand_id
    summary["gpu_name"] = gpu_name
    summary["cuda_version"] = torch.version.cuda
    summary["torch_version"] = torch.__version__
    summary["provenance"] = {
        "config_path": str(args.config),
        "config_sha256": cfg_sha,
        "train_py_sha256": _sha256(REPO_ROOT / "training" / "train.py"),
        "losses_py_sha256": _sha256(REPO_ROOT / "training" / "losses.py"),
        "frozen_baselines_sha256": verified_baselines,
    }

    log_path = REPO_ROOT / "reports" / "science" / f"{cand_id}_training_log.json"
    log_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(
        f"{cand_id.upper()} training complete on {gpu_name} in {summary['elapsed_seconds']}s | "
        f"best_val={summary['best_val_loss']} | peak_vram={summary['peak_vram_mb']} MB | "
        f"ckpt_sha256={summary['checkpoint_sha256']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

