"""Reproducible training loop with 1-step -> multi-step rollout curriculum."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
from typing import Any

import numpy as np
import pandas as pd
import torch
from torch.utils.data import DataLoader
import xarray as xr

from data_tools.audit import EXPECTED_CHANNELS, EXPECTED_LAT, EXPECTED_LON, EXPECTED_STATIC
from data_tools.splits import assign_split_indices, build_consecutive_windows, parse_split_specs
from inference.transforms import TransformParams, fit_transform_params, normalize_static_np
from models.transition import MonsoonResCNN
from training.dataset import MonsoonWindowDataset
from training.losses import compute_step_loss


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def _set_seed(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def _run_epoch(
    model: MonsoonResCNN,
    loader: DataLoader,
    static_tensor: torch.Tensor,
    horizon: int,
    loss_cfg: dict[str, float],
    optimizer: torch.optim.Optimizer | None = None,
    grad_clip: float = 1.0,
) -> float:
    is_train = optimizer is not None
    model.train(is_train)
    total_loss = 0.0
    n_batches = 0

    ctx = torch.enable_grad() if is_train else torch.inference_mode()
    with ctx:
        for hist, targets, step_phases in loader:
            if is_train:
                optimizer.zero_grad(set_to_none=True)
            cur_hist = hist
            step_losses = []
            for k in range(horizon):
                pred = model(cur_hist, static_tensor, step_phases[:, k])
                loss_k = compute_step_loss(
                    pred,
                    targets[:, k],
                    w_state_mse=float(loss_cfg["state_mse"]),
                    w_tp_l1=float(loss_cfg["tp_l1"]),
                    w_grad_l1=float(loss_cfg["gradient_l1"]),
                )
                step_losses.append(loss_k)
                cur_hist = torch.cat([cur_hist[:, 1:], pred.unsqueeze(1)], dim=1)

            loss = torch.stack(step_losses).mean()
            if is_train:
                loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), grad_clip)
                optimizer.step()

            total_loss += float(loss.item())
            n_batches += 1

    return total_loss / max(n_batches, 1)


def train_and_export(
    repo_root: Path,
    data_cfg: dict[str, Any],
    model_cfg: dict[str, Any],
    train_cfg: dict[str, Any],
) -> dict[str, Any]:
    """Train MonsoonResCNN on 2005-2017, select by 2018-2019 val loss, and export artifacts."""
    seed = int(train_cfg["seed"])
    _set_seed(seed)

    ds_cfg = data_cfg["dataset"]
    sp_cfg = data_cfg["splits"]
    arch = model_cfg["architecture"]
    loss_cfg = train_cfg["loss_weights"]

    nc_path = (repo_root / ds_cfg["external_data_dir"] / ds_cfg["nc_filename"]).resolve()
    with xr.open_dataset(nc_path) as ds:
        data_phys = np.asarray(ds["data"].values, dtype=np.float32)
        static_phys = np.asarray(ds["static"].values, dtype=np.float32)
        dates = pd.to_datetime(ds["time"].values).normalize()

    specs = parse_split_specs(sp_cfg)
    split_indices = assign_split_indices(dates, specs)
    history_days = int(sp_cfg["history_days"])

    # Fit normalization strictly on training split (2005-2017)
    transform_params = fit_transform_params(
        train_data=data_phys[split_indices["train"]],
        static_data=static_phys,
        channels=EXPECTED_CHANNELS,
        static_channels=EXPECTED_STATIC,
    )
    static_norm = torch.from_numpy(normalize_static_np(static_phys, transform_params))

    model = MonsoonResCNN(
        history_days=int(arch["in_history_days"]),
        dynamic_channels=int(arch["dynamic_channels"]),
        static_channels=int(arch["static_channels"]),
        hidden_channels=int(arch["hidden_channels"]),
        num_blocks=int(arch["num_blocks"]),
    )

    base_lr = float(train_cfg["learning_rate"])
    batch_size = int(train_cfg["batch_size"])
    grad_clip = float(train_cfg["grad_clip_norm"])

    stages = [{"horizon": 1, "epochs": int(train_cfg["stage1_epochs"]), "lr_scale": 1.0}]
    stages.extend(train_cfg.get("rollout_curriculum", []))

    best_val_loss = float("inf")
    best_state: dict[str, torch.Tensor] | None = None
    history_log: list[dict[str, Any]] = []

    for stage_idx, stage in enumerate(stages):
        horizon = int(stage["horizon"])
        epochs = int(stage["epochs"])
        lr = base_lr * float(stage["lr_scale"])

        train_windows = build_consecutive_windows(dates, split_indices["train"], history_days, horizon)
        val_windows = build_consecutive_windows(dates, split_indices["val"], history_days, horizon)

        train_ds = MonsoonWindowDataset(data_phys, dates, train_windows, transform_params, history_days)
        val_ds = MonsoonWindowDataset(data_phys, dates, val_windows, transform_params, history_days)

        train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
        val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)

        optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=float(train_cfg["weight_decay"]))

        stage_best = float("inf")
        for epoch in range(1, epochs + 1):
            tr_loss = _run_epoch(model, train_loader, static_norm, horizon, loss_cfg, optimizer, grad_clip)
            va_loss = _run_epoch(model, val_loader, static_norm, horizon, loss_cfg, optimizer=None)
            row = {
                "stage": stage_idx + 1,
                "horizon": horizon,
                "epoch": epoch,
                "train_loss": round(tr_loss, 6),
                "val_loss": round(va_loss, 6),
            }
            history_log.append(row)
            print(f"[stage={stage_idx+1} h={horizon} epoch={epoch}/{epochs}] train={tr_loss:.4f} val={va_loss:.4f}", flush=True)
            if va_loss < stage_best:
                stage_best = va_loss
            # Track best checkpoint on the longest horizon reached
            if stage_idx == len(stages) - 1 and va_loss < best_val_loss:
                best_val_loss = va_loss
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    if best_state is None:
        best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    # Export artifacts & checkpoint
    art_dir = repo_root / "artifacts"
    ckpt_dir = repo_root / "checkpoints"
    demo_dir = repo_root / "demo_inputs"
    art_dir.mkdir(parents=True, exist_ok=True)
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    demo_dir.mkdir(parents=True, exist_ok=True)

    ckpt_path = ckpt_dir / "model.pt"
    static_path = art_dir / "static.npz"
    transforms_path = art_dir / "transforms.json"
    manifest_path = art_dir / "manifest.json"

    torch.save(best_state, ckpt_path)
    np.savez_compressed(static_path, static=static_phys.astype(np.float32))
    transform_params.save(transforms_path)

    grid_bytes = np.concatenate([EXPECTED_LAT, EXPECTED_LON]).astype("<f8").tobytes()
    grid_hash = hashlib.sha256(grid_bytes).hexdigest()

    ckpt_sha = _sha256_file(ckpt_path)
    manifest = {
        "schema_version": "1.0.0",
        "model_name": f"{arch['name']}-{arch['version']}",
        "model_hash": ckpt_sha,
        "architecture": arch,
        "checkpoint_path": "../checkpoints/model.pt",
        "checkpoint_sha256": ckpt_sha,
        "static_path": "static.npz",
        "static_sha256": _sha256_file(static_path),
        "transforms_path": "transforms.json",
        "transforms_sha256": _sha256_file(transforms_path),
        "transform_version": transform_params.version,
        "grid_hash": grid_hash,
        "channels": list(EXPECTED_CHANNELS),
        "units": ["K", "mm/day", "m/s", "m/s", "Pa", "kg/m^2"],
        "latitudes": [float(x) for x in EXPECTED_LAT],
        "longitudes": [float(x) for x in EXPECTED_LON],
        "context_steps": history_days,
        "max_steps": 14,
        "training_splits": {k: list(sp_cfg[k]) for k in ("train", "val", "test")},
        "seed": seed,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    # Export one allowed training-year 3-day demo fixture (inputs only, no targets/forecast)
    tr_idx = split_indices["train"]
    demo_start = int(tr_idx[len(tr_idx) // 2])  # mid-training monsoon sample
    demo_hist = data_phys[demo_start : demo_start + 3].astype(np.float32)
    last_date = dates[demo_start + 2]
    doy = int(last_date.dayofyear)
    angle = 2.0 * np.pi * doy / 365.0
    demo_payload = {
        "provenance": {
            "source": "india_climate_train.nc (training partition only)",
            "dates": [dates[demo_start + i].strftime("%Y-%m-%d") for i in range(3)],
            "doy_last_input": doy,
        },
        "init_states": demo_hist.tolist(),
        "doy_sincos": [float(np.sin(angle)), float(np.cos(angle))],
        "steps": 10,
        "perturbation": None,
    }
    demo_path = demo_dir / "sample_initial_state.json"
    demo_path.write_text(json.dumps(demo_payload) + "\n", encoding="utf-8")

    summary = {
        "best_val_loss": round(best_val_loss, 6),
        "history": history_log,
        "manifest_path": str(manifest_path),
        "checkpoint_sha256": manifest["checkpoint_sha256"],
        "demo_input_path": str(demo_path),
    }
    (repo_root / "reports" / "science" / "training_log.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    return summary

