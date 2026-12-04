"""Stations. GET /stations is shared by every page (station dropdowns).

Part 1 (Station Explorer) owns the TODO endpoints below.
"""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from api.deps import get_db

router = APIRouter(prefix="/stations", tags=["stations"])


@router.get("")
def list_stations(conn: sqlite3.Connection = Depends(get_db)):
    """All stations, sorted by name: [{station_id, name, lat, lon, capacity}, ...]"""
    rows = conn.execute(
        "SELECT station_id, name, lat, lon, capacity FROM stations ORDER BY name"
    ).fetchall()
    return [dict(r) for r in rows]


@router.get("/{station_id}")
def get_station(station_id: str, conn: sqlite3.Connection = Depends(get_db)):
    row = conn.execute(
        "SELECT station_id, gbfs_id, name, lat, lon, capacity FROM stations WHERE station_id = ?",
        (station_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Unknown station '{station_id}'")
    return dict(row)


# TODO (Part 1): GET /stations/{station_id}/status
#   Live bikes/docks from bluebike.gbfs, cached ~60 seconds per station.
#
# TODO (Part 1): GET /stations/{station_id}/empty-rates
#   From status_snapshots (open stations only): share of snapshots with
#   bikes == 0 and docks == 0, grouped by day of week x hour in Boston time,
#   holidays excluded, with a weekday/weekend fallback under 4 days of data.
#   Response shape: CONTRACTS.md. Method: README.
