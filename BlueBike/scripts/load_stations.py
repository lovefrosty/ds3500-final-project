"""Download the current station list from GBFS into the `stations` table.

Usage:  python scripts/load_stations.py
Rerun any time; existing stations are updated in place.
"""
import _path  # noqa: F401

from bluebike.config import BUILD_DB_PATH
from bluebike.db import get_connection
from bluebike.gbfs import fetch_station_info


def save_stations(conn, rows: list[dict]) -> int:
    conn.executemany(
        """INSERT INTO stations (station_id, gbfs_id, name, lat, lon, capacity)
           VALUES (:station_id, :gbfs_id, :name, :lat, :lon, :capacity)
           ON CONFLICT(station_id) DO UPDATE SET
               gbfs_id=excluded.gbfs_id, name=excluded.name, lat=excluded.lat,
               lon=excluded.lon, capacity=excluded.capacity""",
        rows,
    )
    conn.commit()
    return len(rows)


def main() -> None:
    rows = fetch_station_info()
    conn = get_connection(BUILD_DB_PATH)  # the full database, never the sample
    n = save_stations(conn, rows)
    print(f"Saved {n} stations. Example: {rows[0]['station_id']} = {rows[0]['name']}")


if __name__ == "__main__":
    main()
