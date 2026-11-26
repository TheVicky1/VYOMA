"""Reproducible training loop with 1->2->4->8->10 rollout curriculum & checkpoint resume."""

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
from inference.transforms import fit_transform_params, normalize_static_np
from models.transition import MonsoonResCNN
from training.dataset import MonsoonWindowDataset
from training.losses import compute_step_loss


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


def set_deterministic_seed(seed: int) -> None:
    """Seed Python, NumPy, and PyTorch RNGs deterministically."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def save_training_checkpoint(
    path: Path,
    model: torch.nn.Module,
    optimizer: torch.optim.Optimizer,
    scheduler: torch.optim.lr_scheduler.LRScheduler | None,
    stage_idx: int,
    epoch: int,
    global_step: int,
    best_val_loss: float,
    metadata: dict[str, Any] | None = None,
) -> None:
    """Persist full resumable training state (model, optimizer, scheduler, RNGs, provenance)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "model_state_dict": model.state_dict(),
        "optimizer_state_dict": optimizer.state_dict(),
        "scheduler_state_dict": scheduler.state_dict() if scheduler is not None else None,
        "stage_idx": int(stage_idx),
        "epoch": int(epoch),
        "global_step": int(global_step),
        "best_val_loss": float(best_val_loss),
        "rng_python": random.getstate(),
        "rng_numpy": np.random.get_state(),
        "rng_torch": torch.get_rng_state(),
        "metadata": metadata or {},
    }
    torch.save(payload, path)


def load_training_checkpoint(
    path: Path,
    model: torch.nn.Module,
    optimizer: torch.optim.Optimizer | None = None,
    scheduler: torch.optim.lr_scheduler.LRScheduler | None = None,
    restore_rng: bool = True,
) -> dict[str, Any]:
    """Restore model, optimizer, scheduler, and RNG states from a training checkpoint."""
    ckpt = torch.load(path, map_location="cpu", weights_only=False)
    model.load_state_dict(ckpt["model_state_dict"])
    if optimizer is not None and "optimizer_state_dict" in ckpt:
        optimizer.load_state_dict(ckpt["optimizer_state_dict"])
    if scheduler is not None and ckpt.get("scheduler_state_dict") is not None:
        scheduler.load_state_dict(ckpt["scheduler_state_dict"])
    if restore_rng:
        if "rng_python" in ckpt:
            random.setstate(ckpt["rng_python"])
        if "rng_numpy" in ckpt:
            np.random.set_state(ckpt["rng_numpy"])
        if "rng_torch" in ckpt:
            torch.set_rng_state(ckpt["rng_torch"])
    return ckpt


def _run_epoch(
    model: MonsoonResCNN,
    loader: DataLoader,
    static_tensor: torch.Tensor,
    horizon: int,
    loss_cfg: dict[str, Any],
    optimizer: torch.optim.Optimizer | None = None,
    grad_clip: float = 1.0,
    global_step: int = 0,
    device: str = "cpu",
    return_diagnostics: bool = False,
) -> tuple[float, int] | tuple[float, int, dict[str, Any]]:
    is_train = optimizer is not None
    model.train(is_train)
    total_loss = 0.0
    n_batches = 0
    ch_mse_sum = torch.zeros(len(EXPECTED_CHANNELS), dtype=torch.float64, device=device)
    lead_loss_sum = torch.zeros(horizon, dtype=torch.float64, device=device)
    t2m_bias_sum = 0.0
    t2m_pred_var_sum = 0.0
    t2m_tgt_var_sum = 0.0
    grad_norms: list[float] = []

    ch_w_list = loss_cfg.get("channel_weights")
    ch_w = torch.tensor(ch_w_list, dtype=torch.float32, device=device) if ch_w_list else None
    step_mode = str(loss_cfg.get("step_weighting", "uniform"))
    if step_mode == "linear" and horizon > 1:
        raw_sw = torch.arange(1, horizon + 1, dtype=torch.float32, device=device)
        step_weights = raw_sw / raw_sw.sum()
    else:
        step_weights = torch.full((horizon,), 1.0 / horizon, dtype=torch.float32, device=device)

    ctx = torch.enable_grad() if is_train else torch.inference_mode()
    with ctx:
        for hist, targets, step_phases in loader:
            hist = hist.to(device, non_blocking=True)
            targets = targets.to(device, non_blocking=True)
            step_phases = step_phases.to(device, non_blocking=True)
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
                    w_tp_var=float(loss_cfg.get("tp_var", 0.0)),
                    channel_weights=ch_w,
                )
                step_losses.append(loss_k * step_weights[k])
                with torch.no_grad():
                    lead_loss_sum[k] += float(loss_k.item())
                    ch_mse_sum += ((pred - targets[:, k]) ** 2).mean(dim=(0, 2, 3)).to(torch.float64)
                    if k == horizon - 1:
                        t2m_pred = pred[:, 0]
                        t2m_tgt = targets[:, k, 0]
                        t2m_bias_sum += float((t2m_pred - t2m_tgt).mean().item())
                        t2m_pred_var_sum += float(t2m_pred.var(dim=(-2, -1), unbiased=False).mean().item())
                        t2m_tgt_var_sum += float(t2m_tgt.var(dim=(-2, -1), unbiased=False).mean().item())
                cur_hist = torch.cat([cur_hist[:, 1:], pred.unsqueeze(1)], dim=1)

            loss = torch.stack(step_losses).sum()
            if not torch.isfinite(loss):
                raise FloatingPointError(f"Non-finite training/val loss detected at global_step={global_step}: {loss.item()}")
            if is_train:
                loss.backward()
                grad_norm = torch.nn.utils.clip_grad_norm_(model.parameters(), grad_clip)
                if not torch.isfinite(grad_norm):
                    raise FloatingPointError(f"Non-finite gradient norm detected at global_step={global_step}: {grad_norm.item()}")
                grad_norms.append(float(grad_norm.item()))
                optimizer.step()
                global_step += 1

            total_loss += float(loss.item())
            n_batches += 1

    mean_loss = total_loss / max(n_batches, 1)
    if not return_diagnostics:
        return mean_loss, global_step

    denom = max(n_batches * horizon, 1)
    per_ch = {ch: round(float(ch_mse_sum[i].item() / denom), 6) for i, ch in enumerate(EXPECTED_CHANNELS)}
    per_lead = [round(float(lead_loss_sum[k].item() / max(n_batches, 1)), 6) for k in range(horizon)]
    diag = {
        "per_channel_mse": per_ch,
        "per_lead_loss": per_lead,
        "t2m_final_lead_bias_norm": round(t2m_bias_sum / max(n_batches, 1), 6),
        "t2m_final_lead_var_ratio": round(t2m_pred_var_sum / max(t2m_tgt_var_sum, 1e-12), 6),
    }
    if grad_norms:
        diag["grad_norm_mean"] = round(sum(grad_norms) / len(grad_norms), 6)
        diag["grad_norm_max"] = round(max(grad_norms), 6)
    return mean_loss, global_step, diag


def train_and_export(
    repo_root: Path,
    data_cfg: dict[str, Any],
    model_cfg: dict[str, Any],
    train_cfg: dict[str, Any],
    checkpoint_out_dir: Path | None = None,
    artifacts_out_dir: Path | None = None,
    export_demo: bool = True,
    device: str = "cpu",
) -> dict[str, Any]:
    """Train MonsoonResCNN on 2005-2017, select by 2018-2019 val loss, and export candidate artifacts."""
    import time as _time

    t_start = _time.perf_counter()
    seed = int(train_cfg["seed"])
    set_deterministic_seed(seed)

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
    static_norm = torch.from_numpy(normalize_static_np(static_phys, transform_params)).to(device)

    model = MonsoonResCNN(
        history_days=int(arch["in_history_days"]),
        dynamic_channels=int(arch["dynamic_channels"]),
        static_channels=int(arch["static_channels"]),
        hidden_channels=int(arch["hidden_channels"]),
        num_blocks=int(arch["num_blocks"]),
    ).to(device)

    base_lr = float(train_cfg.get("learning_rate") or train_cfg["optimizer"]["learning_rate"])
    weight_decay = float(train_cfg.get("weight_decay") or train_cfg["optimizer"]["weight_decay"])
    batch_size = int(train_cfg["batch_size"])
    grad_clip = float(train_cfg["grad_clip_norm"])

    stages = [{"horizon": 1, "epochs": int(train_cfg["stage1_epochs"]), "lr_scale": 1.0}]
    stages.extend(train_cfg.get("rollout_curriculum", []))

    best_val_loss = float("inf")
    best_state: dict[str, torch.Tensor] | None = None
    history_log: list[dict[str, Any]] = []
    global_step = 0

    ckpt_dir = Path(checkpoint_out_dir) if checkpoint_out_dir else (repo_root / "checkpoints")
    art_dir = Path(artifacts_out_dir) if artifacts_out_dir else (repo_root / "artifacts")
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    art_dir.mkdir(parents=True, exist_ok=True)

    for stage_idx, stage in enumerate(stages):
        horizon = int(stage["horizon"])
        epochs = int(stage["epochs"])
        lr = base_lr * float(stage["lr_scale"])

        train_windows = build_consecutive_windows(dates, split_indices["train"], history_days, horizon)
        val_windows = build_consecutive_windows(dates, split_indices["val"], history_days, horizon)

        train_ds = MonsoonWindowDataset(data_phys, dates, train_windows, transform_params, history_days)
        val_ds = MonsoonWindowDataset(data_phys, dates, val_windows, transform_params, history_days)

        dl_gen = torch.Generator().manual_seed(seed + stage_idx)
        train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True, generator=dl_gen)
        val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False)

        optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)
        scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(epochs, 1))

        stage_best = float("inf")
        for epoch in range(1, epochs + 1):
            current_lr = float(optimizer.param_groups[0]["lr"])
            tr_loss, global_step, tr_diag = _run_epoch(
                model,
                train_loader,
                static_norm,
                horizon,
                loss_cfg,
                optimizer,
                grad_clip,
                global_step,
                device=device,
                return_diagnostics=True,
            )
            va_loss, _, va_diag = _run_epoch(
                model,
                val_loader,
                static_norm,
                horizon,
                loss_cfg,
                optimizer=None,
                device=device,
                return_diagnostics=True,
            )
            scheduler.step()

            row = {
                "stage": stage_idx + 1,
                "horizon": horizon,
                "epoch": epoch,
                "global_step": global_step,
                "lr": round(current_lr, 8),
                "train_loss": round(tr_loss, 6),
                "val_loss": round(va_loss, 6),
                "grad_norm_mean": tr_diag.get("grad_norm_mean"),
                "grad_norm_max": tr_diag.get("grad_norm_max"),
                "train_per_channel_mse": tr_diag["per_channel_mse"],
                "val_per_channel_mse": va_diag["per_channel_mse"],
                "train_per_lead_loss": tr_diag["per_lead_loss"],
                "val_per_lead_loss": va_diag["per_lead_loss"],
                "val_t2m_final_lead_bias_norm": va_diag["t2m_final_lead_bias_norm"],
                "val_t2m_final_lead_var_ratio": va_diag["t2m_final_lead_var_ratio"],
            }
            history_log.append(row)
            print(
                f"[stage={stage_idx+1} h={horizon} epoch={epoch}/{epochs}] "
                f"train={tr_loss:.4f} val={va_loss:.4f} lr={current_lr:.6g} "
                f"t2m_bias={va_diag['t2m_final_lead_bias_norm']:+.4f}",
                flush=True,
            )
            if va_loss < stage_best:
                stage_best = va_loss
            if stage_idx == len(stages) - 1 and va_loss < best_val_loss:
                best_val_loss = va_loss
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

        save_training_checkpoint(
            ckpt_dir / f"resume_stage{stage_idx + 1}_h{horizon}.pt",
            model=model,
            optimizer=optimizer,
            scheduler=scheduler,
            stage_idx=stage_idx,
            epoch=epochs,
            global_step=global_step,
            best_val_loss=best_val_loss,
            metadata={"horizon": horizon, "seed": seed},
        )

    if best_state is None:
        best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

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
        "checkpoint_path": str(ckpt_path),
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

    demo_path = repo_root / "demo_inputs" / "sample_initial_state.json"
    if export_demo:
        demo_path.parent.mkdir(parents=True, exist_ok=True)
        tr_idx = split_indices["train"]
        demo_start = int(tr_idx[len(tr_idx) // 2])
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
        demo_path.write_text(json.dumps(demo_payload) + "\n", encoding="utf-8")

    elapsed_s = _time.perf_counter() - t_start
    peak_vram_mb = (
        round(torch.cuda.max_memory_allocated() / (1024 * 1024), 2)
        if device.startswith("cuda") and torch.cuda.is_available()
        else None
    )
    summary = {
        "best_val_loss": round(best_val_loss, 6),
        "elapsed_seconds": round(elapsed_s, 2),
        "device": device,
        "peak_vram_mb": peak_vram_mb,
        "history": history_log,
        "manifest_path": str(manifest_path),
        "checkpoint_sha256": manifest["checkpoint_sha256"],
        "demo_input_path": str(demo_path),
    }
    return summary
