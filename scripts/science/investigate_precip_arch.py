"""Read-only investigation of precipitation coupling, effective receptive field, and architecture alternatives.

Does NOT train any model, modify production models/checkpoints, or access 2020-2021 test data.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import statistics
import sys
import time
from typing import Any

import numpy as np
import torch
from torch import nn
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evaluation.data_loader import build_eval_windows, load_eval_dataset, phase_for_date  # noqa: E402
from evaluation.official_ref import (  # noqa: E402
    BOX_BAY_OF_BENGAL,
    CHANNELS,
    NLAT,
    NLON,
    box_mask,
    make_shock,
    near_mask,
)
from evaluation.shocks import SHOCK_STEPS, _load_eval_std  # noqa: E402
from inference.engine import load_engine  # noqa: E402
from inference.transforms import normalize_dynamic_np, normalize_static_np  # noqa: E402
from models.transition import ChannelLayerNorm, MonsoonResCNN  # noqa: E402


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _safe_corr(a: np.ndarray, b: np.ndarray) -> float | None:
    af = a.ravel().astype(np.float64)
    bf = b.ravel().astype(np.float64)
    if af.std() < 1e-12 or bf.std() < 1e-12:
        return None
    return round(float(np.corrcoef(af, bf)[0, 1]), 4)


# ---------------------------------------------------------------------------
# Untrained architectural prototypes (in-memory only for compute/RF/param audit)
# ---------------------------------------------------------------------------


class _DilatedBlock(nn.Module):
    def __init__(self, channels: int, dilation: int) -> None:
        super().__init__()
        self.conv1 = nn.Conv2d(channels, channels, 3, padding=dilation, dilation=dilation, padding_mode="replicate")
        self.norm1 = ChannelLayerNorm(channels)
        self.act = nn.GELU()
        self.conv2 = nn.Conv2d(channels, channels, 3, padding=dilation, dilation=dilation, padding_mode="replicate")
        self.norm2 = ChannelLayerNorm(channels)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = self.act(self.norm1(self.conv1(x)))
        out = self.norm2(self.conv2(out))
        return self.act(out + x)


class _ProtoDilatedResCNN(nn.Module):
    def __init__(self, hidden: int = 48, dilations: tuple[int, ...] = (1, 2, 2, 1)) -> None:
        super().__init__()
        self.stem = nn.Sequential(nn.Conv2d(22, hidden, 3, padding=1, padding_mode="replicate"), ChannelLayerNorm(hidden), nn.GELU())
        self.blocks = nn.Sequential(*(_DilatedBlock(hidden, d) for d in dilations))
        self.head = nn.Conv2d(hidden, 6, 3, padding=1, padding_mode="replicate")

    def forward(self, h: torch.Tensor, s: torch.Tensor, p: torch.Tensor) -> torch.Tensor:
        bsz, _, _, hh, ww = h.shape
        x = torch.cat([h.reshape(bsz, 18, hh, ww), s.unsqueeze(0).expand(bsz, -1, -1, -1), p.view(bsz, 2, 1, 1).expand(bsz, 2, hh, ww)], dim=1)
        return h[:, -1] + self.head(self.blocks(self.stem(x)))


class _MultiScaleBlock(nn.Module):
    def __init__(self, channels: int = 48, d_wide: int = 3) -> None:
        super().__init__()
        half = channels // 2
        self.b_local = nn.Conv2d(channels, half, 3, padding=1, padding_mode="replicate")
        self.b_wide = nn.Conv2d(channels, half, 3, padding=d_wide, dilation=d_wide, padding_mode="replicate")
        self.norm1 = ChannelLayerNorm(channels)
        self.act = nn.GELU()
        self.fuse = nn.Conv2d(channels, channels, 3, padding=1, padding_mode="replicate")
        self.norm2 = ChannelLayerNorm(channels)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = torch.cat([self.b_local(x), self.b_wide(x)], dim=1)
        out = self.act(self.norm1(out))
        out = self.norm2(self.fuse(out))
        return self.act(out + x)


class _ProtoMultiScaleResCNN(nn.Module):
    def __init__(self, hidden: int = 48, num_blocks: int = 4) -> None:
        super().__init__()
        self.stem = nn.Sequential(nn.Conv2d(22, hidden, 3, padding=1, padding_mode="replicate"), ChannelLayerNorm(hidden), nn.GELU())
        self.blocks = nn.Sequential(*(_MultiScaleBlock(hidden, d_wide=3) for _ in range(num_blocks)))
        self.head = nn.Conv2d(hidden, 6, 3, padding=1, padding_mode="replicate")

    def forward(self, h: torch.Tensor, s: torch.Tensor, p: torch.Tensor) -> torch.Tensor:
        bsz, _, _, hh, ww = h.shape
        x = torch.cat([h.reshape(bsz, 18, hh, ww), s.unsqueeze(0).expand(bsz, -1, -1, -1), p.view(bsz, 2, 1, 1).expand(bsz, 2, hh, ww)], dim=1)
        return h[:, -1] + self.head(self.blocks(self.stem(x)))


class _ProtoLightUNet(nn.Module):
    def __init__(self, base: int = 32) -> None:
        super().__init__()
        self.enc1 = nn.Sequential(nn.Conv2d(22, base, 3, padding=1, padding_mode="replicate"), ChannelLayerNorm(base), nn.GELU())
        self.pool = nn.AvgPool2d(2)
        self.enc2 = nn.Sequential(nn.Conv2d(base, base * 2, 3, padding=1, padding_mode="replicate"), ChannelLayerNorm(base * 2), nn.GELU())
        self.bot = nn.Sequential(nn.Conv2d(base * 2, base * 2, 3, padding=1, padding_mode="replicate"), ChannelLayerNorm(base * 2), nn.GELU())
        self.up = nn.Upsample(scale_factor=2, mode="bilinear", align_corners=False)
        self.dec1 = nn.Sequential(nn.Conv2d(base * 3, base, 3, padding=1, padding_mode="replicate"), ChannelLayerNorm(base), nn.GELU())
        self.head = nn.Conv2d(base, 6, 3, padding=1, padding_mode="replicate")

    def forward(self, h: torch.Tensor, s: torch.Tensor, p: torch.Tensor) -> torch.Tensor:
        bsz, _, _, hh, ww = h.shape
        x = torch.cat([h.reshape(bsz, 18, hh, ww), s.unsqueeze(0).expand(bsz, -1, -1, -1), p.view(bsz, 2, 1, 1).expand(bsz, 2, hh, ww)], dim=1)
        e1 = self.enc1(x)
        e2 = self.bot(self.enc2(self.pool(e1)))
        d1 = self.dec1(torch.cat([self.up(e2), e1], dim=1))
        return h[:, -1] + self.head(d1)


class _GlobalContextBlock(nn.Module):
    def __init__(self, channels: int = 48) -> None:
        super().__init__()
        self.conv1 = nn.Conv2d(channels, channels, 3, padding=1, padding_mode="replicate")
        self.norm1 = ChannelLayerNorm(channels)
        self.act = nn.GELU()
        self.conv2 = nn.Conv2d(channels, channels, 3, padding=1, padding_mode="replicate")
        self.norm2 = ChannelLayerNorm(channels)
        self.gate = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Conv2d(channels, channels // 4, 1), nn.GELU(), nn.Conv2d(channels // 4, channels, 1), nn.Sigmoid())

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        out = self.act(self.norm1(self.conv1(x)))
        out = self.norm2(self.conv2(out))
        out = out * self.gate(out)
        return self.act(out + x)


class _ProtoSpatialMixResCNN(nn.Module):
    def __init__(self, hidden: int = 48, num_blocks: int = 4) -> None:
        super().__init__()
        self.stem = nn.Sequential(nn.Conv2d(22, hidden, 3, padding=1, padding_mode="replicate"), ChannelLayerNorm(hidden), nn.GELU())
        self.blocks = nn.Sequential(*(_GlobalContextBlock(hidden) for _ in range(num_blocks)))
        self.head = nn.Conv2d(hidden, 6, 3, padding=1, padding_mode="replicate")

    def forward(self, h: torch.Tensor, s: torch.Tensor, p: torch.Tensor) -> torch.Tensor:
        bsz, _, _, hh, ww = h.shape
        x = torch.cat([h.reshape(bsz, 18, hh, ww), s.unsqueeze(0).expand(bsz, -1, -1, -1), p.view(bsz, 2, 1, 1).expand(bsz, 2, hh, ww)], dim=1)
        return h[:, -1] + self.head(self.blocks(self.stem(x)))


def _measure_erf(eng: Any, hist: np.ndarray, phase: list[float]) -> dict[str, Any]:
    """Measure Jacobian sensitivity |d(out[16, 18]) / d(in_last[16+dy, 18+dx])| as function of radius."""
    model = eng._model
    params = eng._transform_params
    static_t = torch.from_numpy(normalize_static_np(eng._static_physical, params)).unsqueeze(0)
    h_norm = torch.from_numpy(normalize_dynamic_np(hist, params)).unsqueeze(0).requires_grad_(True)
    p_t = torch.tensor(phase, dtype=torch.float32).unsqueeze(0)

    out = model(h_norm, static_t, p_t)
    # Sum absolute or individual sensitivity for tp (ch=1) and t2m (ch=0) at center (16, 18)
    center_tp = out[0, 1, 16, 18]
    grad_tp = torch.autograd.grad(center_tp, h_norm, retain_graph=True)[0][0, -1]  # [6, 32, 36]
    sens_map = grad_tp.abs().sum(dim=0).detach().numpy()  # [32, 36]

    yy, xx = np.indices((NLAT, NLON))
    dist = np.sqrt((yy - 16) ** 2 + (xx - 18) ** 2)
    cheb = np.maximum(np.abs(yy - 16), np.abs(xx - 18))
    tot_sens = float(sens_map.sum())
    by_radius = {}
    for r in range(0, 13):
        mask = cheb <= r
        by_radius[f"cheb_le_{r}"] = round(float(sens_map[mask].sum() / max(tot_sens, 1e-12)), 4)
    half_mass_r = next((r for r in range(0, 13) if by_radius[f"cheb_le_{r}"] >= 0.50), None)
    r90 = next((r for r in range(0, 13) if by_radius[f"cheb_le_{r}"] >= 0.90), None)
    r99 = next((r for r in range(0, 13) if by_radius[f"cheb_le_{r}"] >= 0.99), None)
    return {
        "center_cell": [16, 18],
        "target_channel": "tp",
        "cumulative_sensitivity_by_chebyshev_radius": by_radius,
        "erf_50pct_radius": half_mass_r,
        "erf_90pct_radius": r90,
        "erf_99pct_radius": r99,
        "max_nonzero_cheb_radius": int(cheb[sens_map > 1e-9].max()) if (sens_map > 1e-9).any() else 0,
        "mean_weighted_euclid_radius": round(float((dist * sens_map).sum() / max(tot_sens, 1e-12)), 3),
    }


def _bench_proto(model: nn.Module, name: str, theo_rf: str) -> dict[str, Any]:
    model.eval()
    n_params = sum(p.numel() for p in model.parameters())
    h = torch.randn(1, 3, 6, NLAT, NLON)
    s = torch.randn(2, NLAT, NLON)
    p = torch.tensor([[0.0, 1.0]])
    with torch.inference_mode():
        for _ in range(2):
            cur = h
            for _k in range(10):
                nxt = model(cur, s, p)
                cur = torch.cat([cur[:, 1:], nxt.unsqueeze(1)], dim=1)
        ts = []
        for _ in range(10):
            t0 = time.perf_counter()
            cur = h
            for _k in range(10):
                nxt = model(cur, s, p)
                cur = torch.cat([cur[:, 1:], nxt.unsqueeze(1)], dim=1)
            ts.append((time.perf_counter() - t0) * 1000.0)
    return {
        "name": name,
        "parameters": int(n_params),
        "param_overhead_vs_baseline_pct": round(100.0 * (n_params - 179286) / 179286.0, 2),
        "theoretical_receptive_field": theo_rf,
        "cpu_10step_mean_ms": round(statistics.mean(ts), 2),
        "cpu_10step_median_ms": round(statistics.median(ts), 2),
    }


def main() -> int:
    t0 = time.perf_counter()
    c3a_sha = _sha256(REPO_ROOT / "checkpoints" / "model.pt")
    c5a_sha = _sha256(REPO_ROOT / "checkpoints" / "candidates" / "c5" / "c5a_retry" / "model.pt")
    assert c3a_sha == "502956977a1bce67be2c512b5886c8c907b439dd57f86cd0926345622a55dde8"
    assert c5a_sha == "35d2a35c0b98f0c53d884546d975616ccc7c1f47929391a16d3b3684f48e51e9"

    ga_idx = [w["window_index"] for w in json.loads((REPO_ROOT / "reports" / "science" / "c5a_arabian_26_windows.json").read_text())["windows"]]
    gb_idx = [w["window_index"] for w in json.loads((REPO_ROOT / "reports" / "science" / "c5a_bay_14_windows.json").read_text())["windows"]]
    gd_idx = [w["window_index"] for w in json.loads((REPO_ROOT / "reports" / "science" / "c5a_arabian_10_lost_windows.json").read_text())["windows"]]
    shared_onset = sorted(set(ga_idx) & set(gb_idx))

    data_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "data.yaml").read_text(encoding="utf-8"))
    ds_cfg = data_cfg["dataset"]
    data_dir = (REPO_ROOT / ds_cfg["external_data_dir"]).resolve()
    dataset = load_eval_dataset(data_dir / ds_cfg["nc_filename"], data_cfg["splits"])
    std, _ = _load_eval_std(data_dir / ds_cfg["stats_filename"])
    wins = build_eval_windows(dataset, "val", history_days=3, horizon_days=SHOCK_STEPS)

    eng_c3 = load_engine(REPO_ROOT / "artifacts" / "candidates" / "c3" / "c3a", device="cpu")
    eng_c5 = load_engine(REPO_ROOT / "artifacts" / "candidates" / "c5" / "c5a_retry", device="cpu")

    bay_box = box_mask(BOX_BAY_OF_BENGAL)
    bay_near = near_mask(BOX_BAY_OF_BENGAL)

    # 1. Bay 14 stability regressions: spatial localization & channel correlations across leads 1..8
    bay_corr_tp_tcwv = {ld: [] for ld in range(1, 9)}
    bay_corr_tp_t2m = {ld: [] for ld in range(1, 9)}
    bay_corr_tp_wspd = {ld: [] for ld in range(1, 9)}
    bay_box_frac_tp = {ld: [] for ld in range(1, 9)}
    bay_near_frac_tp = {ld: [] for ld in range(1, 9)}
    bay_peak_lead_ch = {ch: [] for ch in CHANNELS}

    for wi in gb_idx:
        s, _ = wins[wi]
        hist = dataset.data_phys[s : s + 3]
        ph = phase_for_date(dataset.dates[s + 2])
        p5 = eng_c5.rollout(hist, ph, SHOCK_STEPS)
        b5 = eng_c5.rollout(hist, ph, SHOCK_STEPS, delta_physical=make_shock("warm_ocean", hist[-1], std))
        diff = b5 - p5
        z = np.abs(diff) / std[None, :, None, None]
        for ci, ch in enumerate(CHANNELS):
            bay_peak_lead_ch[ch].append(int(np.argmax(z[:, ci].max(axis=(1, 2)))) + 1)
        for ld in range(1, 9):
            k = ld - 1
            dtp = np.abs(diff[k, 1])
            dtcwv = np.abs(diff[k, 5])
            dt2m = np.abs(diff[k, 0])
            dwspd = np.sqrt(diff[k, 2] ** 2 + diff[k, 3] ** 2)
            for lst, other in ((bay_corr_tp_tcwv, dtcwv), (bay_corr_tp_t2m, dt2m), (bay_corr_tp_wspd, dwspd)):
                c = _safe_corr(dtp, other)
                if c is not None:
                    lst[ld].append(c)
            etp = (dtp / std[1]) ** 2
            tot = float(etp.sum())
            bay_box_frac_tp[ld].append(float(etp[bay_box].sum() / max(tot, 1e-12)))
            bay_near_frac_tp[ld].append(float(etp[bay_near].sum() / max(tot, 1e-12)))

    # 2. Arabian 26 vs 10 lost: spatial correlations & onset vs active
    arab_26_onset_e8, arab_26_active_e8 = [], []
    arab_26_corr_tp_tcwv_d4, arab_26_corr_tp_wspd_d4 = [], []
    arab_10_corr_tp_tcwv_d4, arab_10_corr_tp_wspd_d4 = [], []
    for wi in ga_idx:
        s, _ = wins[wi]
        hist = dataset.data_phys[s : s + 3]
        d_init = dataset.dates[s + 2]
        ph = phase_for_date(d_init)
        p5 = eng_c5.rollout(hist, ph, SHOCK_STEPS)
        a5 = eng_c5.rollout(hist, ph, SHOCK_STEPS, delta_physical=make_shock("monsoon_stall", hist[-1], std))
        diff = a5 - p5
        e8 = float(((diff[7] / std[:, None, None]) ** 2).sum())
        if d_init.month in (6, 7, 8, 9):
            arab_26_active_e8.append(e8)
        else:
            arab_26_onset_e8.append(e8)
        c1 = _safe_corr(np.abs(diff[3, 1]), np.abs(diff[3, 5]))
        c2 = _safe_corr(np.abs(diff[3, 1]), np.sqrt(diff[3, 2] ** 2 + diff[3, 3] ** 2))
        if c1 is not None:
            arab_26_corr_tp_tcwv_d4.append(c1)
        if c2 is not None:
            arab_26_corr_tp_wspd_d4.append(c2)

    for wi in gd_idx:
        s, _ = wins[wi]
        hist = dataset.data_phys[s : s + 3]
        ph = phase_for_date(dataset.dates[s + 2])
        p5 = eng_c5.rollout(hist, ph, SHOCK_STEPS)
        a5 = eng_c5.rollout(hist, ph, SHOCK_STEPS, delta_physical=make_shock("monsoon_stall", hist[-1], std))
        diff = a5 - p5
        c1 = _safe_corr(np.abs(diff[3, 1]), np.abs(diff[3, 5]))
        c2 = _safe_corr(np.abs(diff[3, 1]), np.sqrt(diff[3, 2] ** 2 + diff[3, 3] ** 2))
        if c1 is not None:
            arab_10_corr_tp_tcwv_d4.append(c1)
        if c2 is not None:
            arab_10_corr_tp_wspd_d4.append(c2)

    # 3. ERF measurement on demo input
    demo = json.loads((REPO_ROOT / "demo_inputs" / "sample_initial_state.json").read_text(encoding="utf-8"))
    demo_hist = np.asarray(demo["init_states"], dtype=np.float32)
    demo_phase = demo["doy_sincos"]
    erf_c3a = _measure_erf(eng_c3, demo_hist, demo_phase)
    erf_c5a = _measure_erf(eng_c5, demo_hist, demo_phase)

    # 4. Prototype benchmarks (untrained)
    protos = [
        _bench_proto(MonsoonResCNN(), "MonsoonResCNN (Current Baseline)", "21x21 (radius 10)"),
        _bench_proto(_ProtoDilatedResCNN(), "Option 1: DilatedResCNN (d=1,2,2,1)", "29x29 (radius 14)"),
        _bench_proto(_ProtoMultiScaleResCNN(), "Option 2: MultiScaleBranchResCNN (d=1 & d=3)", "37x37 (radius 18)"),
        _bench_proto(_ProtoLightUNet(), "Option 3: LightweightUNet (2-level 32x36->16x18)", "Global (~42x42 effective)"),
        _bench_proto(_ProtoSpatialMixResCNN(), "Option 4: GlobalContext-Gated ResCNN", "Global (adaptive pool)"),
    ]

    precip_analysis = {
        "provenance": {"c3a_sha256": c3a_sha, "c5a_sha256": c5a_sha, "shared_onset_windows": shared_onset},
        "bay_14_coupling": {
            "mean_peak_z_lead_by_channel": {ch: round(float(np.mean(bay_peak_lead_ch[ch])), 2) for ch in CHANNELS},
            "spatial_corr_tp_tcwv_by_lead": {f"day_{ld}": round(float(np.mean(bay_corr_tp_tcwv[ld])), 4) for ld in range(1, 9)},
            "spatial_corr_tp_t2m_by_lead": {f"day_{ld}": round(float(np.mean(bay_corr_tp_t2m[ld])), 4) for ld in range(1, 9)},
            "spatial_corr_tp_wspd_by_lead": {f"day_{ld}": round(float(np.mean(bay_corr_tp_wspd[ld])), 4) for ld in range(1, 9)},
            "tp_energy_inside_box_frac_by_lead": {f"day_{ld}": round(float(np.mean(bay_box_frac_tp[ld])), 4) for ld in range(1, 9)},
            "tp_energy_inside_near_frac_by_lead": {f"day_{ld}": round(float(np.mean(bay_near_frac_tp[ld])), 4) for ld in range(1, 9)},
        },
        "arabian_26_vs_10": {
            "group_a_onset_n": len(arab_26_onset_e8),
            "group_a_onset_day8_e": round(float(np.mean(arab_26_onset_e8)), 4) if arab_26_onset_e8 else None,
            "group_a_active_n": len(arab_26_active_e8),
            "group_a_active_day8_e": round(float(np.mean(arab_26_active_e8)), 4) if arab_26_active_e8 else None,
            "group_a_day4_corr_tp_tcwv": round(float(np.mean(arab_26_corr_tp_tcwv_d4)), 4),
            "group_a_day4_corr_tp_wspd": round(float(np.mean(arab_26_corr_tp_wspd_d4)), 4),
            "group_d_day4_corr_tp_tcwv": round(float(np.mean(arab_10_corr_tp_tcwv_d4)), 4),
            "group_d_day4_corr_tp_wspd": round(float(np.mean(arab_10_corr_tp_wspd_d4)), 4),
        },
    }

    arch_comp = {
        "current_model_audit": {
            "class": "MonsoonResCNN",
            "parameters": 179286,
            "conv_layers": 10,
            "kernel_size": 3,
            "stride": 1,
            "dilation": 1,
            "padding": "1 (replicate)",
            "normalization": "ChannelLayerNorm",
            "activation": "GELU",
            "theoretical_rf": "21x21 (radius 10)",
            "measured_erf_c3a": erf_c3a,
            "measured_erf_c5a": erf_c5a,
        },
        "untrained_prototype_benchmarks": protos,
    }

    (REPO_ROOT / "reports" / "science" / "precipitation_coupling_analysis.json").write_text(
        json.dumps(precip_analysis, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n"
    )
    (REPO_ROOT / "reports" / "science" / "architecture_comparison.json").write_text(
        json.dumps(arch_comp, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(f"Investigation complete in {time.perf_counter() - t0:.1f}s")
    print("PRECIP:", json.dumps(precip_analysis, indent=2))
    print("ARCH:", json.dumps(arch_comp, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
