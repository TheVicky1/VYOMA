"""CLI to audit the delivered dataset and generate reports/science/data_audit.json."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import xarray as xr
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from data_tools.audit import EXPECTED_CHANNELS, inspect_netcdf  # noqa: E402
from data_tools.splits import (  # noqa: E402
    assert_no_leakage,
    assign_split_indices,
    build_consecutive_windows,
    compute_train_only_stats,
    parse_split_specs,
)


def main() -> int:
    cfg_path = REPO_ROOT / "configs" / "ml" / "data.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    ds_cfg = cfg["dataset"]
    sp_cfg = cfg["splits"]

    data_dir = (REPO_ROOT / ds_cfg["external_data_dir"]).resolve()
    nc_path = data_dir / ds_cfg["nc_filename"]
    stats_path = data_dir / ds_cfg["stats_filename"]

    audit_report = inspect_netcdf(
        nc_path=nc_path,
        stats_path=stats_path,
        expected_nc_sha256=ds_cfg.get("expected_nc_sha256"),
        expected_stats_sha256=ds_cfg.get("expected_stats_sha256"),
    )

    with xr.open_dataset(nc_path) as ds:
        dates = pd.to_datetime(ds["time"].values).normalize()
        data_arr = np.asarray(ds["data"].values, dtype=np.float32)

    specs = parse_split_specs(sp_cfg)
    split_indices = assign_split_indices(dates, specs)
    history_days = int(sp_cfg["history_days"])
    max_horizon = int(sp_cfg["max_horizon_days"])

    windows_10 = {
        name: build_consecutive_windows(dates, idx, history_days=history_days, horizon_days=10)
        for name, idx in split_indices.items()
    }
    windows_14 = {
        name: build_consecutive_windows(dates, idx, history_days=history_days, horizon_days=max_horizon)
        for name, idx in split_indices.items()
    }
    assert_no_leakage(windows_10, dates, history_days=history_days)
    assert_no_leakage(windows_14, dates, history_days=history_days)

    train_stats = compute_train_only_stats(data_arr, split_indices["train"], EXPECTED_CHANNELS)

    audit_report["splits"] = {
        name: {
            "start": specs[name].start.strftime("%Y-%m-%d"),
            "end": specs[name].end.strftime("%Y-%m-%d"),
            "day_count": int(len(split_indices[name])),
            "windows_h10": len(windows_10[name]),
            "windows_h14": len(windows_14[name]),
        }
        for name in ("train", "val", "test")
    }
    audit_report["train_only_stats"] = train_stats

    out_path = REPO_ROOT / "reports" / "science" / "data_audit.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(audit_report, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote data audit report to {out_path}")
    failed = [k for k, v in audit_report["checks"].items() if v is False]
    if failed:
        print(f"FAILED CHECKS: {failed}", file=sys.stderr)
        return 1
    print("All data audit checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

