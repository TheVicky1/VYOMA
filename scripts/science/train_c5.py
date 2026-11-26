"""Launch an isolated, deterministic C5 CUDA candidate without touching C3-A."""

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
from training.train import train_and_export  # noqa: E402

FROZEN = {
    "active_c3a": ("checkpoints/model.pt", "502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8"),
    "c3a_candidate": ("checkpoints/candidates/c3/c3a/model.pt", "502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8"),
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Train one bounded C5 candidate on CUDA.")
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required; refusing CPU fallback.")

    frozen = {}
    for name, (relative, expected) in FROZEN.items():
        actual = digest(REPO_ROOT / relative)
        if actual != expected:
            raise RuntimeError(f"Frozen {name} mismatch: {actual}")
        frozen[name] = actual

    config_path = (REPO_ROOT / args.config).resolve()
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    ckpt_dir = (REPO_ROOT / config["output"]["checkpoint_dir"]).resolve()
    artifact_dir = (REPO_ROOT / config["output"]["artifacts_dir"]).resolve()
    if (ckpt_dir / "model.pt").exists() or (artifact_dir / "manifest.json").exists():
        raise RuntimeError("Refusing to overwrite an existing C5 candidate.")
    if ckpt_dir in [(REPO_ROOT / p).parent.resolve() for p, _ in FROZEN.values()]:
        raise RuntimeError("Candidate output collides with a frozen artifact.")

    data_cfg = yaml.safe_load((REPO_ROOT / config["data_config"]).read_text(encoding="utf-8"))
    model_cfg = yaml.safe_load((REPO_ROOT / config["model_config"]).read_text(encoding="utf-8"))
    dataset_cfg = data_cfg["dataset"]
    nc_path = (REPO_ROOT / dataset_cfg["external_data_dir"] / dataset_cfg["nc_filename"]).resolve()
    with xr.open_dataset(nc_path) as ds:
        dates = pd.to_datetime(ds["time"].values).normalize()
    splits = assign_split_indices(dates, parse_split_specs(data_cfg["splits"]))
    if set(splits) != {"train", "val", "test"}:
        raise RuntimeError("Unexpected split set")

    torch.cuda.reset_peak_memory_stats()
    summary = train_and_export(
        repo_root=REPO_ROOT,
        data_cfg=data_cfg,
        model_cfg=model_cfg,
        train_cfg=config,
        checkpoint_out_dir=ckpt_dir,
        artifacts_out_dir=artifact_dir,
        export_demo=False,
        device="cuda",
    )
    summary.update({
        "candidate_id": config["candidate_id"],
        "gpu_name": torch.cuda.get_device_name(0),
        "cuda_version": torch.version.cuda,
        "torch_version": torch.__version__,
        "provenance": {
            "config_sha256": digest(config_path),
            "train_py_sha256": digest(REPO_ROOT / "training" / "train.py"),
            "losses_py_sha256": digest(REPO_ROOT / "training" / "losses.py"),
            "frozen_baselines_sha256": frozen,
            "train_count": int(len(splits["train"])),
            "val_count": int(len(splits["val"])),
            "test_sealed_count": int(len(splits["test"])),
        },
    })
    out = REPO_ROOT / "reports" / "science" / f"{config['candidate_id']}_training_log.json"
    out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"candidate": config["candidate_id"], "seconds": summary["elapsed_seconds"], "checkpoint": summary["checkpoint_sha256"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

