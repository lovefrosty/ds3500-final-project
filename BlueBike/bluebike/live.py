"""Live bikes/docks for one station, from the GBFS feed, cached ~60 seconds.

Part 1 serves this at GET /stations/{id}/status. Part 3 (Availability) should
call get_live_status() directly for its starting count instead of going
through HTTP, so both share one cache and one feed download per minute.

One download of the feed returns every station, so the cache holds the whole
system and any station lookup within CACHE_SECONDS reuses it.
"""
from __future__ import annotations

import sqlite3
import threading
import time
from datetime import datetime, timezone

from bluebike import gbfs

CACHE_SECONDS = 60


class LiveFeedError(RuntimeError):
    """The GBFS feed couldn't be reached or parsed."""


_lock = threading.Lock()
_cache: dict = {"fetched_mono": None, "by_station": {}}
_now = time.monotonic  # tests replace this to move the clock


def clear_cache() -> None:
    with _lock:
        _cache["fetched_mono"] = None
        _cache["by_station"] = {}


def _refresh(conn: sqlite3.Connection) -> None:
    gbfs_to_code = {
        r["gbfs_id"]: r["station_id"]
        for r in conn.execute("SELECT gbfs_id, station_id FROM stations WHERE gbfs_id IS NOT NULL")
    }
    try:
        rows = gbfs.fetch_station_status(gbfs_to_code)
    except Exception as exc:  # network error, timeout, bad JSON, unexpected shape
        raise LiveFeedError(f"Couldn't reach the Bluebikes live feed: {exc}") from exc
    _cache["by_station"] = {r["station_id"]: r for r in rows}
    _cache["fetched_mono"] = _now()


def get_live_status(conn: sqlite3.Connection, station_id: str) -> dict | None:
    """Current counts for one station, or None if the live feed doesn't list it.

    Returns {station_id, bikes, ebikes, docks, is_renting, is_returning,
    last_reported, fetched_at}. Times are UTC ISO ('2026-12-04T15:02:11Z');
    last_reported is None if the feed didn't give one.
    Raises LiveFeedError if the cache is stale and the feed can't be reached.
    """
    with _lock:
        fetched = _cache["fetched_mono"]
        if fetched is None or _now() - fetched >= CACHE_SECONDS:
            _refresh(conn)
        row = _cache["by_station"].get(station_id)

    if row is None:
        return None
    reported = row.get("last_reported")
    return {
        "station_id": row["station_id"],
        "bikes": row["bikes"],
        "ebikes": row["ebikes"],
        "docks": row["docks"],
        "is_renting": bool(row["is_renting"]),
        "is_returning": bool(row["is_returning"]),
        "last_reported": (
            datetime.fromtimestamp(int(reported), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            if reported else None
        ),
        "fetched_at": row["ts"],
    }
