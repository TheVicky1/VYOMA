"""Reversible physical <-> model-space transformations shared by training and inference.

Distinction of statistics:
- Release `stats.json` is an all-year (2005-2021) reference used for V1 dataset
  validation and official shock normalization.
- `TransformParams` here is fitted strictly on the training split (2005-2017)
  so no validation/test information leaks into model normalization.
- All external engine inputs and outputs remain in physical units:
  t2m (K), tp (mm/day), u10 (m/s), v10 (m/s), msl (Pa), tcwv (kg/m^2).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

TRANSFORM_VERSION = "v1_train_zscore_log1p_tp"
TP_INDEX = 1
T2M_INDEX = 0
TCWV_INDEX = 5
T2M_MIN_K = 233.15
T2M_MAX_K = 333.15
# Smallest float32 >= 233.15 K and largest float32 <= 333.15 K so clamped
# float32 outputs strictly satisfy [233.15, 333.15] in both float32 and float64.
T2M_CLAMP_MIN_F32 = np.float32(np.nextafter(np.float32(T2M_MIN_K), np.float32(np.inf)))
T2M_CLAMP_MAX_F32 = (
    np.float32(T2M_MAX_K)
    if float(np.float32(T2M_MAX_K)) <= T2M_MAX_K
    else np.float32(np.nextafter(np.float32(T2M_MAX_K), np.float32(-np.inf)))
)


@dataclass(frozen=True)
class TransformParams:
    """Training-fitted normalization parameters for dynamic and static fields."""

    version: str
    channels: tuple[str, ...]
    dynamic_mean: tuple[float, ...]
    dynamic_std: tuple[float, ...]
    static_channels: tuple[str, ...]
    static_mean: tuple[float, ...]
    static_std: tuple[float, ...]
    tp_log1p: bool = True

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        for k in ("channels", "dynamic_mean", "dynamic_std", "static_channels", "static_mean", "static_std"):
            d[k] = list(d[k])
        return d

    @classmethod
    def from_dict(cls, obj: dict[str, Any]) -> TransformParams:
        return cls(
            version=str(obj["version"]),
            channels=tuple(obj["channels"]),
            dynamic_mean=tuple(float(x) for x in obj["dynamic_mean"]),
            dynamic_std=tuple(float(x) for x in obj["dynamic_std"]),
            static_channels=tuple(obj["static_channels"]),
            static_mean=tuple(float(x) for x in obj["static_mean"]),
            static_std=tuple(float(x) for x in obj["static_std"]),
            tp_log1p=bool(obj.get("tp_log1p", True)),
        )

    def save(self, path: Path) -> None:
        Path(path).write_text(json.dumps(self.to_dict(), indent=2) + "\n", encoding="utf-8", newline="\n")

    @classmethod
    def load(cls, path: Path) -> TransformParams:
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def fit_transform_params(
    train_data: np.ndarray,
    static_data: np.ndarray,
    channels: tuple[str, ...] = ("t2m", "tp", "u10", "v10", "msl", "tcwv"),
    static_channels: tuple[str, ...] = ("land_sea_mask", "orography_m"),
) -> TransformParams:
    """Fit normalization statistics strictly on training-split data."""
    arr = np.asarray(train_data, dtype=np.float64).copy()
    arr[:, TP_INDEX] = np.log1p(np.clip(arr[:, TP_INDEX], 0.0, None))
    dyn_mean = tuple(float(x) for x in arr.mean(axis=(0, 2, 3)))
    dyn_std = tuple(float(max(x, 1e-6)) for x in arr.std(axis=(0, 2, 3)))

    st = np.asarray(static_data, dtype=np.float64)
    st_mean = tuple(float(x) for x in st.mean(axis=(1, 2)))
    st_std = tuple(float(max(x, 1e-6)) for x in st.std(axis=(1, 2)))

    return TransformParams(
        version=TRANSFORM_VERSION,
        channels=channels,
        dynamic_mean=dyn_mean,
        dynamic_std=dyn_std,
        static_channels=static_channels,
        static_mean=st_mean,
        static_std=st_std,
        tp_log1p=True,
    )


def normalize_dynamic_np(x_phys: np.ndarray, params: TransformParams) -> np.ndarray:
    """Transform physical state(s) [..., 6, H, W] -> normalized model space."""
    arr = np.asarray(x_phys, dtype=np.float32).copy()
    if params.tp_log1p:
        arr[..., TP_INDEX, :, :] = np.log1p(np.clip(arr[..., TP_INDEX, :, :], 0.0, None))
    mean = np.asarray(params.dynamic_mean, dtype=np.float32).reshape((1,) * (arr.ndim - 3) + (6, 1, 1))
    std = np.asarray(params.dynamic_std, dtype=np.float32).reshape((1,) * (arr.ndim - 3) + (6, 1, 1))
    return ((arr - mean) / std).astype(np.float32, copy=False)


def denormalize_dynamic_np(x_norm: np.ndarray, params: TransformParams) -> np.ndarray:
    """Inverse-transform normalized state(s) [..., 6, H, W] -> bounded physical units."""
    arr = np.asarray(x_norm, dtype=np.float32)
    mean = np.asarray(params.dynamic_mean, dtype=np.float32).reshape((1,) * (arr.ndim - 3) + (6, 1, 1))
    std = np.asarray(params.dynamic_std, dtype=np.float32).reshape((1,) * (arr.ndim - 3) + (6, 1, 1))
    phys = (arr * std + mean).astype(np.float32, copy=True)
    if params.tp_log1p:
        # Clamp log-space before expm1 to avoid float32 overflow on extreme values
        phys[..., TP_INDEX, :, :] = np.expm1(np.clip(phys[..., TP_INDEX, :, :], -10.0, 10.0))
    phys[..., TP_INDEX, :, :] = np.clip(phys[..., TP_INDEX, :, :], 0.0, None)
    phys[..., TCWV_INDEX, :, :] = np.clip(phys[..., TCWV_INDEX, :, :], 0.0, None)
    phys[..., T2M_INDEX, :, :] = np.clip(phys[..., T2M_INDEX, :, :], T2M_CLAMP_MIN_F32, T2M_CLAMP_MAX_F32)
    return phys


def normalize_static_np(static_phys: np.ndarray, params: TransformParams) -> np.ndarray:
    """Normalize static fields [2, H, W] -> float32."""
    arr = np.asarray(static_phys, dtype=np.float32)
    mean = np.asarray(params.static_mean, dtype=np.float32).reshape(2, 1, 1)
    std = np.asarray(params.static_std, dtype=np.float32).reshape(2, 1, 1)
    return ((arr - mean) / std).astype(np.float32, copy=False)


def advance_phase(phase: tuple[float, float] | np.ndarray, steps: int = 1) -> tuple[float, float]:
    """Advance [sin, cos] seasonal phase by `steps` days using exact 2*pi/365 rotation."""
    s = float(phase[0])
    c = float(phase[1])
    angle = 2.0 * math.pi * steps / 365.0
    ca = math.cos(angle)
    sa = math.sin(angle)
    return (s * ca + c * sa, c * ca - s * sa)

