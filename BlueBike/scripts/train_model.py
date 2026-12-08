"""Part 2: build the demand model into the `rate_model` table.

The model is a table of averages: for each station, day of week and hour,
how many bikes left and arrived on average (see bluebike/model.py). It is
built with one SQL query (BUILD_SQL below) over the hourly_flows table.

Usage (from the BlueBike folder):
    python scripts/train_model.py            # real run on the full database
    BLUEBIKE_DB=data/sample.db python scripts/train_model.py --sample
                                             # quick run on the sample (Oct 2025);
                                             # replaces sample.db's model, don't commit it

Only trips before 2026-10-07 are ever used, so Part 4 can test on Oct 7 - Dec 3.

What it does:
    1. TEST: hold back the last few weeks, build the averages from the weeks
       before, predict the held-back weeks, and print how close we got.
    2. SAVE: build the averages again from ALL the weeks into rate_model.
"""
import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bluebike.db import get_connection  # noqa: E402

TRAIN_CUTOFF = "2026-10-07"        # never use this date or later
FULL_TEST_START = "2026-09-01"     # real run: test on Sep 1 - Oct 6, 2026
SAMPLE_TEST_START = "2025-10-25"   # sample run: test on the last week of Oct 2025

# The whole model: average departures and arrivals per station, day of week and hour,
# using only trips before the given date.
BUILD_SQL = """
    SELECT station_id, day_of_week, hour,
           AVG(departures) AS departures,
           AVG(arrivals)   AS arrivals
    FROM hourly_flows
    WHERE date < ?
    GROUP BY station_id, day_of_week, hour
"""

# For testing: each held-back station-hour, what really happened, and what a model
# built from the earlier weeks (temp.test_model) predicts. Stations with no history
# get the all-stations average for that day and hour, same as bluebike/model.py.
TEST_SQL = """
    SELECT f.departures, f.arrivals,
           COALESCE(m.departures, city.departures) AS pred_departures,
           COALESCE(m.arrivals,   city.arrivals)   AS pred_arrivals
    FROM hourly_flows f
    LEFT JOIN temp.test_model m USING (station_id, day_of_week, hour)
    JOIN (SELECT day_of_week, hour, AVG(departures) AS departures, AVG(arrivals) AS arrivals
          FROM temp.test_model GROUP BY day_of_week, hour) city USING (day_of_week, hour)
    WHERE f.date >= ? AND f.date < ?
"""


def save_model(conn, before: str = TRAIN_CUTOFF) -> int:
    """Replace rate_model with averages from trips before `before`. Returns the row count."""
    conn.execute("DELETE FROM rate_model")
    conn.execute(f"INSERT INTO rate_model {BUILD_SQL}", (before,))
    conn.commit()
    return conn.execute("SELECT COUNT(*) FROM rate_model").fetchone()[0]


def test_model(conn, test_start: str) -> dict:
    """Build averages from before `test_start`, predict test_start..cutoff, compare."""
    conn.execute("DROP TABLE IF EXISTS temp.test_model")
    conn.execute(f"CREATE TEMP TABLE test_model AS {BUILD_SQL}", (test_start,))
    rows = pd.read_sql_query(TEST_SQL, conn, params=(test_start, TRAIN_CUTOFF))
    conn.execute("DROP TABLE temp.test_model")

    results = {"station_hours": len(rows)}
    for target in ["departures", "arrivals"]:
        pred, actual = rows[f"pred_{target}"].to_numpy(), rows[target].to_numpy()
        safe = np.clip(pred, 1e-9, None)  # Poisson loss can't take log(0)
        results[target] = {
            "avg_predicted": float(pred.mean()),
            "avg_actual": float(actual.mean()),
            "mae": float(np.abs(pred - actual).mean()),
            "poisson_loss": float(np.mean(safe - actual * np.log(safe))),
            "said_zero_but_bikes_moved": float(((pred == 0) & (actual > 0)).mean()),
        }
    return results


def print_results(results: dict) -> None:
    for target in ["departures", "arrivals"]:
        r = results[target]
        print(f"  {target}:")
        print(f"    average per station-hour: predicted {r['avg_predicted']:.2f}, "
              f"actual {r['avg_actual']:.2f}  ({r['avg_predicted'] / r['avg_actual'] - 1:+.0%})")
        print(f"    average miss (MAE): {r['mae']:.3f} bikes")
        print(f"    Poisson loss: {r['poisson_loss']:.4f}  (lower is better; compare runs, not alone)")
        print(f"    hours where we said 0 but bikes moved: {r['said_zero_but_bikes_moved']:.1%}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", action="store_true", help="use the test split for data/sample.db")
    args = parser.parse_args()

    conn = get_connection()
    first, last = conn.execute(
        "SELECT MIN(date), MAX(date) FROM hourly_flows WHERE date < ?", (TRAIN_CUTOFF,)).fetchone()
    if first is None:
        sys.exit(f"No hourly_flows rows before {TRAIN_CUTOFF}. Check BLUEBIKE_DB.")
    print(f"Trip history: {first} to {last}")

    # 1. TEST
    test_start = SAMPLE_TEST_START if args.sample else FULL_TEST_START
    if not first < test_start <= last:
        sys.exit(f"Can't test from {test_start}: the data runs {first} to {last}. "
                 "Use --sample for data/sample.db.")
    results = test_model(conn, test_start)
    print(f"\nTest: averages from before {test_start}, predicting {test_start} to {last} "
          f"({results['station_hours']:,} station-hours)")
    print_results(results)

    # 2. SAVE
    count = save_model(conn)
    conn.close()
    print(f"\nSaved {count:,} station/day/hour averages to the rate_model table")


if __name__ == "__main__":
    main()
