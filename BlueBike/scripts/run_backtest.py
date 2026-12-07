"""Part 4: run the backtest and save the results.

Run from the BlueBike folder:

    python scripts/run_backtest.py

It tests from 6am, 9am, 12pm, 3pm, 6pm and 9pm (Boston time) on every day we
have snapshots, for every station, 30 min to 12 hours ahead (same day only).
Results go into the backtest_results table; running it again replaces them.
Use --every-hours 1 for more tests (slower) or 6 for fewer (faster).
"""
import argparse
import time

import _path  # noqa: F401  (lets this script import bluebike)

from bluebike.accuracy import (
    BOSTON, choose_start_times, get_simulation, parse_utc, run_backtest, save_results,
)
from bluebike.config import DB_PATH
from bluebike.db import get_connection


def main():
    parser = argparse.ArgumentParser(description="Run the Part 4 backtest.")
    parser.add_argument("--every-hours", type=int, default=3)
    args = parser.parse_args()

    conn = get_connection()
    first_ts, last_ts = conn.execute(
        "SELECT MIN(ts), MAX(ts) FROM status_snapshots"
    ).fetchone()
    if first_ts is None:
        print(f"No snapshots in {DB_PATH}. Import them first (see README).")
        return

    first_day = parse_utc(first_ts).astimezone(BOSTON).date()
    last_day = parse_utc(last_ts).astimezone(BOSTON).date()
    station_ids = [r["station_id"] for r in conn.execute(
        "SELECT DISTINCT station_id FROM status_snapshots ORDER BY station_id"
    )]
    start_times = choose_start_times(first_day, last_day, every_hours=args.every_hours)
    simulate_fn, method = get_simulation()

    print(f"Database: {DB_PATH}")
    print(f"{len(station_ids)} stations, {first_day} to {last_day}, "
          f"{len(start_times)} start times, simulation: {method}")

    started = time.perf_counter()
    results = run_backtest(conn, simulate_fn, start_times, station_ids)
    saved = save_results(conn, results, method)
    seconds = time.perf_counter() - started

    print(f"Saved {saved:,} tests in {seconds:.1f} s")
    conn.close()


if __name__ == "__main__":
    main()
