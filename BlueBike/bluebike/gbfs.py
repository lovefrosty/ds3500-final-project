"""Fetch and parse Bluebikes' live GBFS feeds.

Uses only the standard library. Used by scripts/load_stations.py, and by
Part 1 (Station Explorer) and Part 3 (Availability), which call
fetch_station_status() once per request for a station's current counts.
"""
from __future__ import annotations

import json
import ssl
import urllib.request
from datetime import datetime, timezone

from bluebike.config import GBFS_STATION_INFO_URL, GBFS_STATION_STATUS_URL


def _ssl_context() -> ssl.SSLContext:
    # python.org installs on macOS sometimes lack root certificates; certifi fixes that.
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def fetch_json(url: str, timeout: int = 20) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "bluebike-class-project"})
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as resp:
        return json.loads(resp.read().decode("utf-8"))


def parse_station_info(payload: dict) -> list[dict]:
    """GBFS station_information -> rows for the `stations` table.

    station_id = the short code used in trip files (GBFS `short_name`);
    gbfs_id = the feed's own id. Falls back to gbfs id if short_name is missing.
    """
    rows = []
    for s in payload["data"]["stations"]:
        rows.append({
            "station_id": str(s.get("short_name") or s["station_id"]),
            "gbfs_id": str(s["station_id"]),
            "name": s.get("name", ""),
            "lat": float(s["lat"]),
            "lon": float(s["lon"]),
            "capacity": int(s["capacity"]) if s.get("capacity") is not None else None,
        })
    return rows


def parse_station_status(payload: dict, gbfs_to_code: dict[str, str],
                         fetched_at: datetime | None = None) -> list[dict]:
    """GBFS station_status -> rows for the `status_snapshots` table.

    gbfs_to_code maps GBFS ids to station codes (from the `stations` table).
    Stations not in the map are skipped (usually brand-new stations; rerun
    scripts/load_stations.py to pick them up).
    """
    fetched_at = fetched_at or datetime.now(timezone.utc)
    ts = fetched_at.strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for s in payload["data"]["stations"]:
        code = gbfs_to_code.get(str(s["station_id"]))
        if code is None:
            continue
        rows.append({
            "station_id": code,
            "ts": ts,
            "bikes": int(s.get("num_bikes_available", 0)),
            "ebikes": s.get("num_ebikes_available"),
            "docks": int(s.get("num_docks_available", 0)),
            "is_renting": int(bool(s.get("is_renting", 1))),
            "is_returning": int(bool(s.get("is_returning", 1))),
            "last_reported": s.get("last_reported"),
        })
    return rows


def fetch_station_info() -> list[dict]:
    return parse_station_info(fetch_json(GBFS_STATION_INFO_URL))


def fetch_station_status(gbfs_to_code: dict[str, str]) -> list[dict]:
    return parse_station_status(fetch_json(GBFS_STATION_STATUS_URL), gbfs_to_code)
