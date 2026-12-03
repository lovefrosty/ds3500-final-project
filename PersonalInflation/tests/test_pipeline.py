"""Part 0 tests: loading and cleaning FRED files, and the shared calculations."""
from pathlib import Path

import pandas as pd
import pytest

from inflation.analysis import annual_average, percent_change, yoy_inflation
from inflation.pipeline import run_pipeline

MESSY_FILE = Path(__file__).parent / "fixtures" / "messy_fred.csv"

CONFIG = {
    "validation": {"required_columns": ["date", "value"]},
    "cleaning": {
        "remove_duplicates": True,
        "remove_missing": True,
        "keep_from_year": 1990,
        "remove_outliers": False,
        "outlier_iqr_multiplier": 1.5,
    },
}


def test_pipeline_cleans_messy_file():
    # 8 rows: one "." (FRED's missing value), one "error", one duplicate month,
    # one row from 1985 (before keep_from_year), and one real price spike (500)
    df, report = run_pipeline(MESSY_FILE, CONFIG)

    assert report["rows_loaded"] == 8
    assert report["not_numbers"] == 2
    assert report["duplicates_removed"] == 1
    assert report["missing_removed"] == 2
    assert report["old_rows_removed"] == 1
    assert report["outliers_removed"] == 0
    assert list(df["value"]) == [100.0, 101.0, 500.0, 102.0]  # spike kept: outliers are off


def test_pipeline_can_remove_outliers_when_turned_on():
    config = {"validation": CONFIG["validation"], "cleaning": dict(CONFIG["cleaning"], remove_outliers=True)}
    df, report = run_pipeline(MESSY_FILE, config)

    assert report["outliers_removed"] == 1
    assert 500.0 not in list(df["value"])


def test_pipeline_rejects_wrong_number_of_columns(tmp_path):
    bad_file = tmp_path / "bad.csv"
    bad_file.write_text("a,b,c\n1,2,3\n")
    with pytest.raises(ValueError):
        run_pipeline(bad_file, CONFIG)


def test_percent_change():
    assert percent_change(100, 105) == pytest.approx(5.0)


def test_annual_average_drops_partial_years():
    dates = pd.date_range("2020-01-01", "2021-03-01", freq="MS")  # 2020 full, 2021 only 3 months
    df = pd.DataFrame({"date": dates, "value": range(len(dates))})
    yearly = annual_average(df)

    assert list(yearly["year"]) == [2020]
    assert yearly["value"].iloc[0] == pytest.approx(5.5)  # average of 0..11


def test_annual_average_keeps_a_year_with_a_gap():
    # Like the real data: October 2025 is missing (government shutdown),
    # and 2026 isn't finished yet
    dates = [d for d in pd.date_range("2024-01-01", "2026-03-01", freq="MS")
             if d != pd.Timestamp("2025-10-01")]
    df = pd.DataFrame({"date": dates, "value": 100.0})
    yearly = annual_average(df)

    assert list(yearly["year"]) == [2024, 2025]   # 2025 kept with 11 months, 2026 dropped
    assert list(yearly["months"]) == [12, 11]


def test_yoy_inflation_works_with_every_other_month():
    # Boston-style data: odd months only, 100 in 2020 and 103 in 2021
    dates = [pd.Timestamp(year, month, 1) for year in (2020, 2021) for month in (1, 3, 5, 7, 9, 11)]
    values = [100] * 6 + [103] * 6
    yoy = yoy_inflation(pd.DataFrame({"date": dates, "value": values}))

    assert len(yoy) == 6  # only 2021 has a value one year earlier
    assert yoy["yoy_pct"].iloc[0] == pytest.approx(3.0)
