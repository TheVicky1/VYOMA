"""Unit and integration tests for data audit, chronological splits, and leakage prevention."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from data_tools.audit import EXPECTED_CHANNELS, inspect_netcdf
from data_tools.splits import (
    assert_no_leakage,
    assign_split_indices,
    build_consecutive_windows,
    compute_train_only_stats,
    parse_split_specs,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
EXTERNAL_NC = (REPO_ROOT / ".." / "monsoon-data" / "v1.0.0" / "india_climate_train.nc").resolve()
EXTERNAL_STATS = (REPO_ROOT / ".." / "monsoon-data" / "v1.0.0" / "stats.json").resolve()


def test_chronological_splits_and_no_leakage() -> None:
    dates = pd.date_range("2005-01-01", "2021-12-31", freq="D")
    specs = parse_split_specs(
        {
            "train": ["2005-01-01", "2017-12-31"],
            "val": ["2018-01-01", "2019-12-31"],
            "test": ["2020-01-01", "2021-12-31"],
        }
    )
    idx = assign_split_indices(dates, specs)
    windows = {
        name: build_consecutive_windows(dates, idx[name], history_days=3, horizon_days=10)
        for name in ("train", "val", "test")
    }
    assert_no_leakage(windows, dates, history_days=3)
    assert len(windows["train"]) > 0
    assert len(windows["val"]) > 0
    assert len(windows["test"]) > 0


def test_gap_not_bridged() -> None:
    dates = pd.to_datetime(
        ["2010-01-01", "2010-01-02", "2010-01-03", "2010-01-05", "2010-01-06"]
    )
    specs = parse_split_specs(
        {
            "train": ["2010-01-01", "2010-12-31"],
            "val": ["2011-01-01", "2011-12-31"],
            "test": ["2012-01-01", "2012-12-31"],
        }
    )
    idx = assign_split_indices(dates, specs)
    windows = build_consecutive_windows(dates, idx["train"], history_days=3, horizon_days=1)
    assert windows == []


def test_leakage_assertion_catches_overlap() -> None:
    dates = pd.date_range("2017-12-25", "2018-01-10", freq="D")
    bad_windows = {
        "train": [(0, 12)],
        "val": [(6, 16)],
    }
    with pytest.raises(AssertionError, match="Date leakage"):
        assert_no_leakage(bad_windows, dates, history_days=3)


def test_train_only_stats_excludes_val_and_test() -> None:
    data = np.zeros((10, 6, 32, 36), dtype=np.float32)
    data[:6] = 1.0
    data[6:] = 100.0
    stats = compute_train_only_stats(data, np.arange(6), EXPECTED_CHANNELS)
    assert stats["train_sample_count"] == 6
    assert all(abs(m - 1.0) < 1e-6 for m in stats["mean"])
    assert all(abs(s) < 1e-6 for s in stats["std"])


@pytest.mark.skipif(not EXTERNAL_NC.is_file(), reason="External v1.0.0 dataset not downloaded")
def test_real_dataset_audit_passes() -> None:
    report = inspect_netcdf(
        EXTERNAL_NC,
        EXTERNAL_STATS,
        expected_nc_sha256="f37bdbd0bd44e6fe951adf36c9a08620075f9d17de391b04c97d61f06797903b",
        expected_stats_sha256="f00103a38a93dcbaea4e4bd31da3db6862812cd2807bd2224c51264054e014a7",
    )
    for check_name, passed in report["checks"].items():
        assert passed is True, f"Dataset audit check failed: {check_name}"

