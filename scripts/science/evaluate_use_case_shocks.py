"""Run the 4 counterfactual use-case shock diagnostics and update C3-A shock evidence."""

from __future__ import annotations

import json
from pathlib import Path
import sys

import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evaluation.use_case_shocks import evaluate_use_case_shocks  # noqa: E402
from inference.engine import load_engine  # noqa: E402

USE_CASE_LIMITATIONS = [
    "Spatial resolution: 1 deg x 1 deg (~111 km) cells represent grid-box daily averages (land and ocean mixed along coasts), not farm-plot or district flood-depth forecasts.",
    "Counterfactual scope: ClimateEngine.rollout() applies delta_physical once to history[-1]; these are initial-condition sensitivity experiments, not continuously forced cyclone simulations.",
    "Agriculture proxy: soil_water_proxy is a simplified 150 mm single-layer bucket with fixed 4 mm/day ET—indicative of relative dry-spell stress, not crop yield.",
    "Wind corridor proxy: u10/v10 represent 10-meter surface winds, whereas utility wind turbines operate at 80-120m hub heights.",
]


def main() -> int:
    engine = load_engine(ROOT / "artifacts", device="cpu")
    data_cfg = yaml.safe_load((ROOT / "configs" / "ml" / "data.yaml").read_text(encoding="utf-8"))
    nc_path = (ROOT / data_cfg["dataset"]["external_data_dir"] / data_cfg["dataset"]["nc_filename"]).resolve()
    splits_cfg = data_cfg["splits"]

    result = evaluate_use_case_shocks(
        engine=engine,
        demo_path=ROOT / "demo_inputs" / "sample_initial_state.json",
        nc_path=nc_path if nc_path.is_file() else None,
        splits_cfg=splits_cfg,
        window_stride=10,
    )

    out_path = ROOT / "reports" / "science" / "use_case_shocks.json"
    out_path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")

    c3a_shock_path = ROOT / "reports" / "science" / "c3a_shock_benchmark.json"
    c3a_report = json.loads(c3a_shock_path.read_text(encoding="utf-8"))
    if c3a_report.get("checkpoint_hash") != result["checkpoint_hash"]:
        raise RuntimeError("c3a_shock_benchmark.json checkpoint_hash mismatch")

    c3a_report.setdefault("shock_diagnostics", {})["use_case_interventions"] = result
    existing_lims = list(c3a_report.get("limitations", []))
    for lim in USE_CASE_LIMITATIONS:
        if lim not in existing_lims:
            existing_lims.append(lim)
    c3a_report["limitations"] = existing_lims

    c3a_shock_path.write_text(json.dumps(c3a_report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} and updated {c3a_shock_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
