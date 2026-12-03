"""Load -> validate -> clean one FRED CSV file (adapted from MP1).

MP1 had separate modules for loading, validating and processing. They are
kept here as three small steps in the same order:

    load_fred_csv()  like MP1's data_loaders.py
    validate()       like MP1's data_validator.py
    clean()          like MP1's data_processor.py

run_pipeline() runs all three and returns the clean data plus a report
of how many rows each step removed, like MP1's cleaning report.
"""
import logging

import pandas as pd

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Step 1: load
# ---------------------------------------------------------------------------
def load_fred_csv(path):
    """Read a FRED CSV and rename its two columns to 'date' and 'value'.

    A FRED file has two columns. The first is the date (FRED calls it
    'observation_date'; older files say 'DATE'). The second is named after
    the series ID, e.g. 'CPIAUCNS'. We rename them by position, so the
    rest of the code never has to know the series ID.
    """
    df = pd.read_csv(path, dtype=str)  # read everything as text first

    if len(df.columns) != 2:
        raise ValueError(
            f"{path} should have 2 columns (date and value) but has {len(df.columns)}"
        )

    df.columns = ["date", "value"]
    logger.info(f"Loaded {len(df)} rows from {path}")
    return df


# ---------------------------------------------------------------------------
# Step 2: validate
# ---------------------------------------------------------------------------
def validate(df, required_columns):
    """Check the columns and turn the text into real dates and numbers.

    FRED writes "." for months with no value (the Boston series only has
    every other month). pd.to_numeric(errors="coerce") turns "." and any
    other non-number into NaN (empty), and clean() removes those rows.

    Returns the converted data and how many values were not numbers.
    """
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")

    bad_values = int(df["value"].isna().sum())
    if bad_values > 0:
        logger.info(f"{bad_values} values were not numbers (for example '.') and are now empty")
    return df, bad_values


# ---------------------------------------------------------------------------
# Step 3: clean
# ---------------------------------------------------------------------------
def remove_outliers_iqr(df, multiplier):
    """Remove rows whose value is far outside the middle 50% (IQR method).

    Turned OFF in config.yaml: a price spike is a real event, not a mistake.
    It's kept so we can show the difference in the demo.
    """
    q1 = df["value"].quantile(0.25)
    q3 = df["value"].quantile(0.75)
    iqr = q3 - q1
    lower = q1 - multiplier * iqr
    upper = q3 + multiplier * iqr
    keep = (df["value"] >= lower) & (df["value"] <= upper)
    return df[keep]


def clean(df, settings):
    """Apply the cleaning steps turned on in config.yaml, in MP1's order.

    Returns the cleaned data and a dictionary counting what each step removed.
    """
    counts = {}

    # 1. Duplicates: the same month listed twice -> keep the first one
    before = len(df)
    if settings.get("remove_duplicates", True):
        df = df.drop_duplicates(subset="date", keep="first")
    counts["duplicates_removed"] = before - len(df)

    # 2. Missing values: empty dates or values (including FRED's ".")
    before = len(df)
    if settings.get("remove_missing", True):
        df = df.dropna(subset=["date", "value"])
    counts["missing_removed"] = before - len(df)

    # 3. Old rows: keep only the years every series has
    before = len(df)
    keep_from_year = settings.get("keep_from_year")
    if keep_from_year is not None:
        df = df[df["date"].dt.year >= keep_from_year]
    counts["old_rows_removed"] = before - len(df)

    # 4. Outliers (off by default, see remove_outliers_iqr)
    before = len(df)
    if settings.get("remove_outliers", False) and len(df) > 0:
        df = remove_outliers_iqr(df, settings.get("outlier_iqr_multiplier", 1.5))
    counts["outliers_removed"] = before - len(df)

    df = df.sort_values("date").reset_index(drop=True)
    return df, counts


# ---------------------------------------------------------------------------
# All three steps together
# ---------------------------------------------------------------------------
def run_pipeline(path, config):
    """Load, validate and clean one file. Returns (clean_data, report)."""
    df = load_fred_csv(path)
    rows_loaded = len(df)

    df, bad_values = validate(df, config["validation"]["required_columns"])
    df, counts = clean(df, config["cleaning"])

    report = {"rows_loaded": rows_loaded, "not_numbers": bad_values}
    report.update(counts)
    report["rows_final"] = len(df)
    return df, report
