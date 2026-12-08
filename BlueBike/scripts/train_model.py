"""Part 2: train the hourly demand model and save it to models/rate_model.pkl.

Usage (from the BlueBike folder):
    python scripts/train_model.py --sample   # quick debug run on data/sample.db (Oct 2025)
    python scripts/train_model.py            # real run on the full database

Only trips before 2026-10-07 are ever used, so Part 4 can test on Oct 7 - Dec 3.
"""
import argparse
import pickle
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bluebike.db import get_connection  # noqa: E402
from bluebike.model import MODEL_PATH, rate_from_tables  # noqa: E402

TRAIN_CUTOFF = "2026-10-07"          # never train on this date or later
FULL_VALID_START = "2026-09-01"      # real run: validate on Sep 1 - Oct 6, 2026
SAMPLE_VALID_START = "2025-10-25"    # debug run: validate on the last week of the sample
TARGETS = ["departures", "arrivals"]
K_CHOICES = [2, 5, 10, 20, 50]


def load_flows():
    conn = get_connection()
    try:
        df = pd.read_sql_query(
            "SELECT station_id, date, hour, day_of_week, month, departures, arrivals "
            "FROM hourly_flows WHERE date < ?",
            conn,
            params=(TRAIN_CUTOFF,),
        )
    finally:
        conn.close()
    return df


def fit_tables(train):
    """Lookup tables for both targets. k is chosen later."""
    use_month = train["month"].nunique() > 1
    model = {"use_month": use_month}

    for target in TARGETS:
        overall = train[target].mean()

        cell_stats = train.groupby(["station_id", "day_of_week", "hour"])[target].agg(["mean", "count"])
        cell = {
            (s, int(d), int(h)): (float(m), int(c))
            for (s, d, h), m, c in zip(cell_stats.index, cell_stats["mean"], cell_stats["count"])
        }

        station_level = (train.groupby("station_id")[target].mean() / overall).to_dict()

        profile_series = train.groupby(["day_of_week", "hour"])[target].mean()
        profile = {(int(d), int(h)): float(v) for (d, h), v in profile_series.items()}

        month_level = {}
        if use_month:
            month_level = {int(m): float(v) for m, v in
                           (train.groupby("month")[target].mean() / overall).items()}

        model[target] = {
            "overall": float(overall),
            "cell": cell,
            "station_level": station_level,
            "profile": profile,
            "month_level": month_level,
        }
    return model


def mae(model, valid, k, use_month):
    """Mean absolute error for departures and arrivals on the validation rows."""
    rows = list(zip(valid["station_id"], valid["day_of_week"], valid["hour"], valid["month"]))
    errors = {}
    for target in TARGETS:
        table = model[target]
        preds = [rate_from_tables(table, k, use_month, s, int(d), int(h), int(m))
                 for s, d, h, m in rows]
        errors[target] = (pd.Series(preds, index=valid.index) - valid[target]).abs().mean()
    return errors


def fmt(errors):
    return f"departures MAE {errors['departures']:.3f}, arrivals MAE {errors['arrivals']:.3f}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", action="store_true", help="debug split for data/sample.db")
    args = parser.parse_args()

    flows = load_flows()
    if flows.empty:
        sys.exit("No hourly_flows rows before 2026-10-07. Check BLUEBIKE_DB.")
    print(f"Loaded {len(flows):,} rows from {flows['date'].min()} to {flows['date'].max()}")

    valid_start = SAMPLE_VALID_START if args.sample else FULL_VALID_START
    train = flows[flows["date"] < valid_start]
    valid = flows[flows["date"] >= valid_start]
    if train.empty or valid.empty:
        sys.exit(f"Split at {valid_start} left train or validation empty. "
                 "Use --sample for data/sample.db.")
    print(f"Train: {len(train):,} rows   Validation: {len(valid):,} rows (from {valid_start})\n")

    tables = fit_tables(train)

    # Baseline: plain station/day/hour average (no pooling, no seasonality)
    baseline = mae(tables, valid, k=0, use_month=False)
    print(f"Baseline:          {fmt(baseline)}")

    best_k, best_errors = None, None
    for k in K_CHOICES:
        errors = mae(tables, valid, k=k, use_month=tables["use_month"])
        print(f"Pooled model k={k:<3} {fmt(errors)}")
        if best_errors is None or sum(errors.values()) < sum(best_errors.values()):
            best_k, best_errors = k, errors

    improvement = 1 - sum(best_errors.values()) / sum(baseline.values())
    print(f"\nBest: k={best_k}  ({improvement:.1%} lower total MAE than the baseline)")
    if improvement <= 0:
        print("WARNING: the model does not beat the baseline on this split.")

    # Refit on ALL pre-cutoff data with the chosen k, then save
    final = fit_tables(flows)
    final["k"] = best_k
    final["baseline_mae"] = baseline
    final["model_mae"] = best_errors

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(final, f)
    print(f"Saved model to {MODEL_PATH}")


if __name__ == "__main__":
    main()