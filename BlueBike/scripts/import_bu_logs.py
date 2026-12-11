"""Import another team's Bluebikes live-feed log into `status_snapshots`.

Source: github.com/AdhamKhouly/bluebikes-logger (BU BA780 "Running on Empty"
team). Their GitHub Action has saved every station's bikes/docks about every
10 minutes since 2026-09-17, one CSV per UTC day.

Usage:
    python scripts/load_stations.py                     # needed first (maps station ids)
    python scripts/import_bu_logs.py                    # default: 2026-10-07 to yesterday
    python scripts/import_bu_logs.py --start 2026-11-01 --end 2026-11-30

Coverage (checked 2026-12-04): sparse before 2026-10-07; about every 10 min,
24/7, from 10-07 to ~11-22; growing gaps after that; only a few dozen
snapshots a day in December. We use Oct 7 - Dec 3 as our fixed snapshot dataset.

Downloads are cached in data/raw/bu-logs/, which is committed to the repo, so
days already there are not downloaded again. Rerunning is safe; duplicate rows
are ignored.
"""
import _path  # noqa: F401

import argparse
import http.client
import time
import urllib.error
import urllib.request
from datetime import date, timedelta

import pandas as pd

from bluebike.config import RAW_DIR
from bluebike.config import BUILD_DB_PATH
from bluebike.db import get_connection
from bluebike.gbfs import _ssl_context

BASE_URL = "https://raw.githubusercontent.com/AdhamKhouly/bluebikes-logger/main/data/"
CACHE_DIR = RAW_DIR / "bu-logs"
DEFAULT_START = "2026-10-07"


def download_day(day: date):
    """Download one day's CSV into the cache; return its path, or None if missing."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    name = f"station_status_{day.isoformat()}.csv"
    dest = CACHE_DIR / name
    is_today_or_later = day >= date.today()
    if dest.exists() and dest.stat().st_size > 0 and not is_today_or_later:
        return dest  # past days don't change; reuse the cached copy
    req = urllib.request.Request(BASE_URL + name, headers={"User-Agent": "bluebike-class-project"})
    for attempt in range(1, 4):
        try:
            with urllib.request.urlopen(req, timeout=120, context=_ssl_context()) as resp:
                data = resp.read()  # full file in memory first, so no partial file is cached
            dest.write_bytes(data)
            return dest
        except urllib.error.HTTPError as exc:
            print(f"  {day}: not available ({exc.code}), skipping")
            return None
        except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as exc:
            if attempt == 3:
                print(f"  {day}: download failed 3 times, skipping (rerun later): {exc}")
                return None
            time.sleep(2 * attempt)  # connection cut off mid-file; wait and retry


def to_snapshot_rows(raw: pd.DataFrame, gbfs_to_code: dict[str, str]) -> tuple[pd.DataFrame, int]:
    """Convert their columns to our status_snapshots columns.

    Drops stations we can't map to a trip-file code and stations that were
    not installed (those report 0 bikes and would look 'empty').
    Returns (rows, number of unmatched station ids).
    """
    raw = raw.copy()
    raw["station_id"] = raw["station_id"].astype(str)
    raw = raw[raw["is_installed"].fillna(1).astype(int) == 1]
    codes = raw["station_id"].map(gbfs_to_code)
    unmatched = raw.loc[codes.isna(), "station_id"].nunique()
    raw = raw[codes.notna()]

    ts = pd.to_datetime(raw["fetched_utc"], format="ISO8601", utc=True)
    out = pd.DataFrame({
        "station_id": codes[codes.notna()],
        "ts": ts.dt.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bikes": raw["num_bikes_available"].astype(int),
        "ebikes": raw["num_ebikes_available"],
        "docks": raw["num_docks_available"].astype(int),
        "is_renting": raw["is_renting"].astype(int),
        "is_returning": raw["is_returning"].astype(int),
        "last_reported": raw["last_reported"],
    })
    return out, unmatched


def main() -> None:
    parser = argparse.ArgumentParser(description="Import the BU team's GBFS log")
    parser.add_argument("--start", default=DEFAULT_START, help="first UTC day, YYYY-MM-DD")
    parser.add_argument("--end", default=str(date.today() - timedelta(days=1)),
                        help="last UTC day, YYYY-MM-DD (default: yesterday)")
    args = parser.parse_args()

    conn = get_connection(BUILD_DB_PATH)  # the full database, never the sample
    gbfs_to_code = {r["gbfs_id"]: r["station_id"]
                    for r in conn.execute("SELECT gbfs_id, station_id FROM stations")}
    if not gbfs_to_code:
        raise SystemExit("The stations table is empty. Run: python scripts/load_stations.py")

    day, end = date.fromisoformat(args.start), date.fromisoformat(args.end)
    total = 0
    while day <= end:
        path = download_day(day)
        if path is not None:
            raw = pd.read_csv(path, dtype={"station_id": str, "legacy_id": str})
            rows, unmatched = to_snapshot_rows(raw, gbfs_to_code)
            before = conn.total_changes
            conn.executemany(
                """INSERT OR IGNORE INTO status_snapshots
                   (station_id, ts, bikes, ebikes, docks, is_renting, is_returning, last_reported)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                rows.astype(object).where(rows.notna(), None).itertuples(index=False, name=None),
            )
            conn.commit()
            added = conn.total_changes - before
            total += added
            n_snaps = rows["ts"].nunique()
            note = f", {unmatched} unmatched stations" if unmatched else ""
            print(f"  {day}: {n_snaps} snapshots, {added:,} rows added{note}")
        day += timedelta(days=1)

    print(f"Done: {total:,} rows added to status_snapshots.")


if __name__ == "__main__":
    main()
