"""Reproducible training loop with 1->2->4->8->10 rollout curriculum & checkpoint resume."""

from __future__ import annotations

from collections.abc import Mapping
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
from models.multiscale import MultiScaleBranchResCNN
from models.transition import MonsoonResCNN
from training.dataset import MonsoonWindowDataset
from training.losses import compute_step_loss


_APPROVED_C6A_ARCH: dict[str, int] = {
    "in_history_days": 3,
    "dynamic_channels": 6,
    "static_channels": 2,
    "hidden_channels": 48,
    "num_blocks": 4,
    "local_dilation": 1,
    "large_dilation": 3,
}
_APPROVED_C6A_PARAMS = 179_286


def _require_arch_int(arch: Mapping[str, Any], key: str, *, min_value: int = 1) -> int:
    if key not in arch:
        raise ValueError(f"Training architecture missing required field: {key}")
    val = arch[key]
    if isinstance(val, bool) or not isinstance(val, int):
        raise ValueError(
            f"Training architecture field {key!r} must be an integer, got {type(val).__name__}"
        )
    if val < min_value:
        raise ValueError(f"Training architecture field {key!r} must be >= {min_value}, got {val}")
    return val


def build_training_model(model_cfg: Mapping[str, Any]) -> torch.nn.Module:
    """Strictly instantiate and validate the training model from model_cfg."""
    if not isinstance(model_cfg, Mapping) or "architecture" not in model_cfg:
        raise ValueError("model_cfg must be a mapping containing an 'architecture' section")
    arch = model_cfg["architecture"]
    if not isinstance(arch, Mapping):
        raise ValueError(f"model_cfg['architecture'] must be a mapping, got {type(arch).__name__}")

    name = arch.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"architecture.name must be a non-empty string, got {name!r}")

    if name == "MonsoonResCNN":
        for forbidden in ("local_dilation", "large_dilation"):
            if forbidden in arch:
                raise ValueError(
                    f"MonsoonResCNN does not accept C6-A field {forbidden!r}; "
                    "use name='MultiScaleBranchResCNN' for C6-A"
                )
        model = MonsoonResCNN(
            history_days=_require_arch_int(arch, "in_history_days"),
            dynamic_channels=_require_arch_int(arch, "dynamic_channels"),
            static_channels=_require_arch_int(arch, "static_channels"),
            hidden_channels=_require_arch_int(arch, "hidden_channels"),
            num_blocks=_require_arch_int(arch, "num_blocks"),
        )
        if type(model) is not MonsoonResCNN:
            raise RuntimeError("Architecture mismatch: expected MonsoonResCNN")
        return model

    if name == "MultiScaleBranchResCNN":
        parsed = {k: _require_arch_int(arch, k) for k in _APPROVED_C6A_ARCH}
        for key, expected in _APPROVED_C6A_ARCH.items():
            if parsed[key] != expected:
                raise ValueError(
                    f"Unsupported MultiScaleBranchResCNN {key}={parsed[key]}; "
                    f"approved C6-A configuration requires {expected}"
                )
        if "phase_dims" in arch and arch["phase_dims"] != 2:
            raise ValueError(f"MultiScaleBranchResCNN requires phase_dims=2, got {arch['phase_dims']!r}")
        if "kernel_size" in arch and arch["kernel_size"] != 3:
            raise ValueError(f"MultiScaleBranchResCNN requires kernel_size=3, got {arch['kernel_size']!r}")
        if "padding_mode" in arch and arch["padding_mode"] != "replicate":
            raise ValueError(
                f"MultiScaleBranchResCNN requires padding_mode='replicate', got {arch['padding_mode']!r}"
            )
        if "predict_residual" in arch and arch["predict_residual"] is not True:
            raise ValueError(
                f"MultiScaleBranchResCNN requires predict_residual=True, got {arch['predict_residual']!r}"
            )

        model = MultiScaleBranchResCNN(
            history_days=parsed["in_history_days"],
            dynamic_channels=parsed["dynamic_channels"],
            static_channels=parsed["static_channels"],
            hidden_channels=parsed["hidden_channels"],
            num_blocks=parsed["num_blocks"],
            local_dilation=parsed["local_dilation"],
            large_dilation=parsed["large_dilation"],
        )
        param_count = sum(p.numel() for p in model.parameters())
        if type(model) is not MultiScaleBranchResCNN or param_count != _APPROVED_C6A_PARAMS:
            raise RuntimeError(
                f"C6-A validation failed: type={type(model).__name__}, params={param_count}"
            )
        return model

    raise ValueError(f"Unsupported training architecture name: {name!r}")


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
    best_state: dict[str, torch.Tensor] | None = None,
    history_log: list[dict[str, Any]] | None = None,
    dl_gen_state: torch.Tensor | None = None,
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
        "rng_cuda": torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None,
        "best_state": best_state,
        "history_log": history_log,
        "dl_gen_state": dl_gen_state,
        "metadata": metadata or {},
    }
    torch.save(payload, path)


def load_training_checkpoint(
    path: Path,
    model: torch.nn.Module,
    optimizer: torch.optim.Optimizer | None = None,
    scheduler: torch.optim.lr_scheduler.LRScheduler | None = None,
    restore_rng: bool = True,
    require_optimizer: bool = False,
    require_scheduler: bool = False,
) -> dict[str, Any]:
    """Restore model, optimizer, scheduler, and RNG states from a training checkpoint."""
    ckpt = torch.load(path, map_location="cpu", weights_only=False)
    if not isinstance(ckpt, Mapping) or "model_state_dict" not in ckpt:
        raise ValueError(f"Corrupt training checkpoint (missing model_state_dict): {path}")

    meta = ckpt.get("metadata") or {}
    if not isinstance(meta, Mapping):
        raise ValueError(f"Corrupt training checkpoint metadata in {path}")
    ckpt_arch = meta.get("architecture_name")
    if ckpt_arch is not None and ckpt_arch != type(model).__name__:
        raise ValueError(
            f"Checkpoint architecture mismatch: checkpoint has {ckpt_arch!r}, "
            f"target model is {type(model).__name__!r}"
        )
    ckpt_params = meta.get("parameter_count")
    actual_params = sum(p.numel() for p in model.parameters())
    if ckpt_params is not None and int(ckpt_params) != actual_params:
        raise ValueError(
            f"Checkpoint parameter count mismatch: checkpoint has {ckpt_params}, "
            f"target model has {actual_params}"
        )

    if (require_optimizer or optimizer is not None) and not ckpt.get("optimizer_state_dict"):
        raise ValueError(f"Training checkpoint missing required optimizer_state_dict: {path}")
    if (require_scheduler or scheduler is not None) and ckpt.get("scheduler_state_dict") is None:
        raise ValueError(f"Training checkpoint missing required scheduler_state_dict: {path}")

    model.load_state_dict(ckpt["model_state_dict"], strict=True)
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
        if ckpt.get("rng_cuda") is not None and torch.cuda.is_available():
            torch.cuda.set_rng_state_all(ckpt["rng_cuda"])
    return dict(ckpt)


def _run_epoch(
    model: torch.nn.Module,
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
    resume_checkpoint_path: Path | None = None,
) -> dict[str, Any]:
    """Train configured model on 2005-2017, select by 2018-2019 val loss, and export candidate artifacts."""
    import time as _time

    t_start = _time.perf_counter()
    seed = int(train_cfg["seed"])
    set_deterministic_seed(seed)
    model = build_training_model(model_cfg).to(device)
    arch = model_cfg["architecture"]

    if arch["name"] != "MonsoonResCNN":
        if checkpoint_out_dir is None or artifacts_out_dir is None:
            raise ValueError(
                f"Non-baseline architecture {arch['name']!r} requires explicit "
                "checkpoint_out_dir and artifacts_out_dir to protect default C3-A paths"
            )
        protected_dirs = {
            (repo_root / "checkpoints").resolve(),
            (repo_root / "artifacts").resolve(),
            (repo_root / "checkpoints" / "candidates" / "c3" / "c3a").resolve(),
            (repo_root / "artifacts" / "candidates" / "c3" / "c3a").resolve(),
            (repo_root / "checkpoints" / "candidates" / "c5" / "c5a_retry").resolve(),
            (repo_root / "artifacts" / "candidates" / "c5" / "c5a_retry").resolve(),
        }
        if Path(checkpoint_out_dir).resolve() in protected_dirs or Path(artifacts_out_dir).resolve() in protected_dirs:
            raise ValueError(
                f"Output directory collides with protected C3-A/C5-A path: "
                f"ckpt={checkpoint_out_dir}, art={artifacts_out_dir}"
            )

    ds_cfg = data_cfg["dataset"]
    sp_cfg = data_cfg["splits"]
    loss_cfg = train_cfg["loss_weights"]

    nc_path = (repo_root / ds_cfg["external_data_dir"] / ds_cfg["nc_filename"]).resolve()
    with xr.open_dataset(nc_path) as ds:
        # Read time metadata first, then materialize only approved training and
        # validation samples.  The sealed test period must never enter memory.
        all_dates = pd.to_datetime(ds["time"].values).normalize()
        specs = parse_split_specs(sp_cfg)
        approved_mask = (
            ((all_dates >= specs["train"].start) & (all_dates <= specs["train"].end))
            | ((all_dates >= specs["val"].start) & (all_dates <= specs["val"].end))
        )
        approved_indices = np.flatnonzero(approved_mask)
        if len(approved_indices) == 0:
            raise ValueError("No approved train/validation samples found in dataset")
        data_phys = np.asarray(ds["data"].isel(time=approved_indices).values, dtype=np.float32)
        static_phys = np.asarray(ds["static"].values, dtype=np.float32)
        dates = all_dates[approved_indices]

    split_indices = assign_split_indices(dates, specs)
    if len(split_indices["test"]) != 0:
        raise AssertionError("Sealed test samples reached the training data path")
    history_days = int(sp_cfg["history_days"])

    # Fit normalization strictly on training split (2005-2017)
    transform_params = fit_transform_params(
        train_data=data_phys[split_indices["train"]],
        static_data=static_phys,
        channels=EXPECTED_CHANNELS,
        static_channels=EXPECTED_STATIC,
    )
    static_norm = torch.from_numpy(normalize_static_np(static_phys, transform_params)).to(device)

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
    start_stage_idx = 0
    start_epoch_in_stage = 1
    mid_stage_resume_ckpt: dict[str, Any] | None = None

    if resume_checkpoint_path is not None:
        resume_p = Path(resume_checkpoint_path)
        if not resume_p.is_file():
            raise FileNotFoundError(f"Resume checkpoint not found: {resume_p}")
        resumed_ckpt = load_training_checkpoint(
            resume_p,
            model=model,
            optimizer=None,
            scheduler=None,
            restore_rng=True,
            require_optimizer=True,
            require_scheduler=True,
        )
        resumed_stage = int(resumed_ckpt["stage_idx"])
        resumed_epoch = int(resumed_ckpt["epoch"])
        if not (0 <= resumed_stage < len(stages)):
            raise ValueError(f"Invalid resumed stage_idx={resumed_stage} for {len(stages)} stages")
        stage_total_epochs = int(stages[resumed_stage]["epochs"])
        if not (0 <= resumed_epoch <= stage_total_epochs):
            raise ValueError(
                f"Invalid resumed epoch={resumed_epoch} for stage {resumed_stage} "
                f"(expected 0..{stage_total_epochs})"
            )
        global_step = int(resumed_ckpt["global_step"])
        best_val_loss = float(resumed_ckpt.get("best_val_loss", float("inf")))
        best_state = resumed_ckpt.get("best_state")
        history_log = list(resumed_ckpt.get("history_log") or [])
        if resumed_epoch >= stage_total_epochs:
            start_stage_idx = resumed_stage + 1
            start_epoch_in_stage = 1
        else:
            start_stage_idx = resumed_stage
            start_epoch_in_stage = resumed_epoch + 1
            mid_stage_resume_ckpt = resumed_ckpt

    ckpt_dir = Path(checkpoint_out_dir) if checkpoint_out_dir else (repo_root / "checkpoints")
    art_dir = Path(artifacts_out_dir) if artifacts_out_dir else (repo_root / "artifacts")
    ckpt_dir.mkdir(parents=True, exist_ok=True)
    art_dir.mkdir(parents=True, exist_ok=True)

    for stage_idx in range(start_stage_idx, len(stages)):
        stage = stages[stage_idx]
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

        epoch_begin = 1
        if mid_stage_resume_ckpt is not None and stage_idx == start_stage_idx:
            optimizer.load_state_dict(mid_stage_resume_ckpt["optimizer_state_dict"])
            scheduler.load_state_dict(mid_stage_resume_ckpt["scheduler_state_dict"])
            if mid_stage_resume_ckpt.get("dl_gen_state") is not None:
                dl_gen.set_state(mid_stage_resume_ckpt["dl_gen_state"])
            epoch_begin = start_epoch_in_stage
            mid_stage_resume_ckpt = None

        stage_best = float("inf")
        for epoch in range(epoch_begin, epochs + 1):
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
                ckpt_dir / "resume_latest.pt",
                model=model,
                optimizer=optimizer,
                scheduler=scheduler,
                stage_idx=stage_idx,
                epoch=epoch,
                global_step=global_step,
                best_val_loss=best_val_loss,
                best_state=best_state,
                history_log=history_log,
                dl_gen_state=dl_gen.get_state(),
                metadata={
                    "horizon": horizon,
                    "seed": seed,
                    "architecture_name": type(model).__name__,
                    "architecture": dict(arch),
                    "parameter_count": sum(p.numel() for p in model.parameters()),
                },
            )

        save_training_checkpoint(
            ckpt_dir / f"resume_stage{stage_idx + 1}_h{horizon}.pt",
            model=model,
            optimizer=optimizer,
            scheduler=scheduler,
            stage_idx=stage_idx,
            epoch=epochs,
            global_step=global_step,
            best_val_loss=best_val_loss,
            best_state=best_state,
            history_log=history_log,
            dl_gen_state=dl_gen.get_state(),
            metadata={
                "horizon": horizon,
                "seed": seed,
                "architecture_name": type(model).__name__,
                "architecture": dict(arch),
                "parameter_count": sum(p.numel() for p in model.parameters()),
            },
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
