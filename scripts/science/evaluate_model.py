"""CLI entrypoint for running split-isolated V4 evaluation."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from evaluation.benchmark import run_benchmark  # noqa: E402
from evaluation.report import write_report_json  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Monsoon Twin V4 evaluation")
    parser.add_argument("--split", choices=("train", "val", "test"), default="val")
    parser.add_argument("--artifact-dir", type=str, default="artifacts")
    parser.add_argument("--max-windows", type=int, default=None)
    parser.add_argument("--allow-test", action="store_true")
    parser.add_argument("--output", type=str, default="reports/science/v4_val_benchmark.json")
    args = parser.parse_args()

    data_cfg = yaml.safe_load((REPO_ROOT / "configs" / "ml" / "data.yaml").read_text(encoding="utf-8"))
    ds_cfg = data_cfg["dataset"]
    nc_path = (REPO_ROOT / ds_cfg["external_data_dir"] / ds_cfg["nc_filename"]).resolve()

    report = run_benchmark(
        nc_path=nc_path,
        artifact_dir=REPO_ROOT / args.artifact_dir,
        splits_cfg=data_cfg["splits"],
        split_name=args.split,
        leads=(1, 4, 8, 10),
        max_windows=args.max_windows,
        allow_test=args.allow_test,
    )
    out_path = REPO_ROOT / args.output
    write_report_json(report, out_path)
    print(f"Wrote V4 evaluation report to {out_path} ({report['dataset_split_hashes']['window_count_succeeded']} windows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

