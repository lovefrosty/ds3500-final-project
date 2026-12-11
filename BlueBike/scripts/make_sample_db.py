"""Copy a small slice of the full database into data/sample.db for teammates.

Usage:  python scripts/make_sample_db.py [--stations 20] [--month 2025-11]

Keeps the N busiest stations, one month of hourly_flows, and all snapshots
for those stations. Small enough to commit to GitHub so everyone can start
building before the full data is ready.
"""
import _path  # noqa: F401

import argparse

from bluebike.config import BUILD_DB_PATH, SAMPLE_DB_PATH
from bluebike.db import get_connection


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stations", type=int, default=20)
    parser.add_argument("--month", help="YYYY-MM to keep (default: latest in the data)")
    args = parser.parse_args()

    if BUILD_DB_PATH.resolve() == SAMPLE_DB_PATH.resolve() or not BUILD_DB_PATH.exists():
        raise SystemExit(f"Needs the full database at {BUILD_DB_PATH}. Build it first (see README).")
    src = get_connection(BUILD_DB_PATH)
    month = args.month or src.execute("SELECT substr(MAX(date), 1, 7) FROM hourly_flows").fetchone()[0]
    if month is None:
        raise SystemExit("hourly_flows is empty. Run scripts/build_flows.py first.")

    top = [r[0] for r in src.execute(
        """SELECT f.station_id FROM hourly_flows f JOIN stations s USING (station_id)
           WHERE f.date LIKE ? GROUP BY f.station_id
           ORDER BY SUM(f.departures + f.arrivals) DESC LIMIT ?""",
        (f"{month}%", args.stations))]
    if not top:
        raise SystemExit("No stations matched. Run scripts/load_stations.py first.")
    src.close()

    # Only now, with the full data checked, replace the old sample.
    if SAMPLE_DB_PATH.exists():
        SAMPLE_DB_PATH.unlink()

    dst = get_connection(SAMPLE_DB_PATH)  # creates the empty tables
    dst.execute("ATTACH DATABASE ? AS src", (str(BUILD_DB_PATH),))
    marks = ",".join("?" * len(top))
    dst.execute(f"INSERT INTO stations SELECT * FROM src.stations WHERE station_id IN ({marks})", top)
    dst.execute(f"""INSERT INTO hourly_flows SELECT * FROM src.hourly_flows
                    WHERE station_id IN ({marks}) AND date LIKE ?""", [*top, f"{month}%"])
    dst.execute(f"INSERT INTO status_snapshots SELECT * FROM src.status_snapshots "
                f"WHERE station_id IN ({marks})", top)
    # The model trained on the FULL data (run scripts/train_model.py first), for these stations
    dst.execute(f"INSERT INTO rate_model SELECT * FROM src.rate_model "
                f"WHERE station_id IN ({marks})", top)
    dst.commit()
    dst.execute("DETACH DATABASE src")
    counts = {t: dst.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
              for t in ("stations", "hourly_flows", "status_snapshots", "rate_model")}
    dst.execute("PRAGMA journal_mode=DELETE")  # single file, no -wal sidecar to commit
    dst.execute("VACUUM")
    dst.close()
    size = SAMPLE_DB_PATH.stat().st_size / 1e6
    print(f"Wrote {SAMPLE_DB_PATH} ({size:.1f} MB) for {month}: {counts}")


if __name__ == "__main__":
    main()
