"""Save every station's live bike and dock counts to `status_snapshots` on a loop.

Usage (leave it running in its own Terminal window):
    caffeinate -i python scripts/collect_gbfs.py            # every 5 minutes
    caffeinate -i python scripts/collect_gbfs.py --every 10 # every 10 minutes
    python scripts/collect_gbfs.py --once                   # single snapshot

`caffeinate -i` stops your Mac from sleeping while it runs. If the lid is
closed or the Mac sleeps, collection pauses; just restart the command.
A failed fetch (Wi-Fi drop, feed hiccup) is logged and retried next cycle.
"""
import _path  # noqa: F401

import argparse
import time
from datetime import datetime

from bluebike.db import get_connection
from bluebike.gbfs import fetch_station_info, fetch_station_status

from load_stations import save_stations


def gbfs_map(conn) -> dict[str, str]:
    return {r["gbfs_id"]: r["station_id"]
            for r in conn.execute("SELECT gbfs_id, station_id FROM stations")}


def save_snapshot(conn, rows: list[dict]) -> int:
    conn.executemany(
        """INSERT OR IGNORE INTO status_snapshots
           (station_id, ts, bikes, ebikes, docks, is_renting, is_returning, last_reported)
           VALUES (:station_id, :ts, :bikes, :ebikes, :docks, :is_renting,
                   :is_returning, :last_reported)""",
        rows,
    )
    conn.commit()
    return len(rows)


def collect_once(conn) -> int:
    mapping = gbfs_map(conn)
    if not mapping:
        save_stations(conn, fetch_station_info())
        mapping = gbfs_map(conn)
    return save_snapshot(conn, fetch_station_status(mapping))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--every", type=float, default=5, help="minutes between snapshots")
    parser.add_argument("--once", action="store_true", help="take one snapshot and exit")
    args = parser.parse_args()

    conn = get_connection()
    last_station_refresh = time.time()
    while True:
        started = time.time()
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            # Refresh the station list every 6 hours to catch new stations.
            if started - last_station_refresh > 6 * 3600:
                save_stations(conn, fetch_station_info())
                last_station_refresh = started
            n = collect_once(conn)
            total = conn.execute("SELECT COUNT(*) FROM status_snapshots").fetchone()[0]
            print(f"[{stamp}] saved {n} stations (total rows: {total:,})", flush=True)
        except Exception as exc:  # keep going through network blips
            print(f"[{stamp}] fetch failed, will retry: {exc}", flush=True)
        if args.once:
            break
        time.sleep(max(0, args.every * 60 - (time.time() - started)))


if __name__ == "__main__":
    main()
