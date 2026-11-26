"""CLI entrypoint for V4-B official shock causality evaluation."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evaluation.report import write_report_json  # noqa: E402
from evaluation.shocks import run_shock_benchmark  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Monsoon Twin V4-B shock causality evaluation")
    parser.add_argument("--split", choices=("train", "val", "test"), default="val")
    parser.add_argument("--artifact-dir", type=str, default="artifacts")
    parser.add_argument("--max-windows", type=int, default=None)
    parser.add_argument("--stride", type=int, default=1)
    parser.add_argument("--allow-test", action="store_true")
    parser.add_argument("--output", type=str, default="reports/science/v4_shock_benchmark.json")
    args = parser.parse_args()

    data_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "data.yaml").read_text(encoding="utf-8"))
    ds_cfg = data_cfg["dataset"]
    data_dir = (REPO_ROOT / ds_cfg["external_data_dir"]).resolve()
    nc_path = data_dir / ds_cfg["nc_filename"]
    stats_path = data_dir / ds_cfg["stats_filename"]

    report = run_shock_benchmark(
        nc_path=nc_path,
        artifact_dir=REPO_ROOT / args.artifact_dir,
        splits_cfg=data_cfg["splits"],
        stats_path=stats_path,
        split_name=args.split,
        max_windows=args.max_windows,
        window_stride=args.stride,
        allow_test=args.allow_test,
    )
    out_path = REPO_ROOT / args.output
    write_report_json(report, out_path)
    sd = report["shock_diagnostics"]
    print(
        f"Wrote V4-B shock report to {out_path} "
        f"({report['dataset_split_hashes']['window_count_succeeded']} windows, "
        f"mean_causality_pts={sd['mean_causality_points_out_of_15']:.2f}/15)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

