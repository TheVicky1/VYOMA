"""JSON-safe scientific report serialization matching contracts/schemas/scientific_report.json."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any


def sanitize_for_json(obj: Any) -> Any:
    """Recursively convert NaN/Inf floats to None (JSON null) and numpy scalars to Python primitives."""
    if isinstance(obj, dict):
        return {k: sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize_for_json(v) for v in obj]
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if hasattr(obj, "item") and callable(obj.item):
        val = obj.item()
        if isinstance(val, float) and not math.isfinite(val):
            return None
        return val
    return obj


def build_scientific_report(
    checkpoint_hash: str,
    dataset_split_hashes: dict[str, Any],
    evaluation_code_ref: str,
    per_lead_metrics: dict[str, Any],
    rain_contingency: dict[str, Any],
    shock_diagnostics: dict[str, Any],
    failed_windows: list[dict[str, Any]],
    limitations: list[str],
    ablations: list[dict[str, Any]] | None = None,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Assemble a ScientificReport dictionary conforming to contracts/schemas/scientific_report.json."""
    report: dict[str, Any] = {
        "schema_version": "1.0.0",
        "checkpoint_hash": checkpoint_hash,
        "dataset_split_hashes": dataset_split_hashes,
        "evaluation_code_ref": evaluation_code_ref,
        "per_lead_metrics": per_lead_metrics,
        "rain_contingency": rain_contingency,
        "shock_diagnostics": shock_diagnostics,
        "ablations": ablations or [],
        "limitations": limitations,
        "failed_windows": failed_windows,
    }
    if extra:
        report.update(extra)
    return sanitize_for_json(report)


def write_report_json(report: dict[str, Any], path: Path) -> None:
    """Write report to JSON strictly disallowing NaN/Infinity."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(sanitize_for_json(report), indent=2, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8")

