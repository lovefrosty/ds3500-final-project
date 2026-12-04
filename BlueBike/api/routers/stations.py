"""Stations. GET /stations is shared by every page (station dropdowns).

Part 1 (Station Explorer) owns GET /stations/{id}/status.
"""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from api.deps import get_db
from bluebike.live import LiveFeedError, get_live_status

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


@router.get("/{station_id}/status")
def get_station_status(station_id: str, conn: sqlite3.Connection = Depends(get_db)):
    """Live bikes and docks right now (Part 1). Feed is cached ~60 s.

    {station_id, name, capacity, bikes, ebikes, docks, is_renting, is_returning,
     last_reported, fetched_at}   (times are UTC ISO; last_reported may be null)

    404: unknown station, or the live feed doesn't list it (e.g. out of service).
    503: the live feed can't be reached.
    """
    station = get_station(station_id, conn)  # 404 if unknown
    try:
        live = get_live_status(conn, station_id)
    except LiveFeedError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    if live is None:
        raise HTTPException(
            status_code=404,
            detail=f"No live data for '{station['name']}' right now; it may be out of service.",
        )
    return {"station_id": station_id, "name": station["name"],
            "capacity": station["capacity"], **live}
