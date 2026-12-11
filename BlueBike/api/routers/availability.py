"""Part 3: chance of finding a bike / a dock, later today.

GET /availability?station_id=...&target_time=ISO-datetime

    1. Validate: station exists (404); target_time parses, is after now, and is
       before midnight tonight Boston time (422 otherwise — "We can only predict
       up to midnight tonight."). No historical fallback; see README, "Why we
       only predict the same day".
    2. Live count from bluebike.live.get_live_status(conn, station_id) (shared
       ~60 s cache, see CONTRACTS.md section 4) + bluebike.model.predict_rates()
       -> simulate the minutes until target_time -> p_bike, p_dock.
    3. Save the result to the `predictions` table.

Returns {"station_id", "name", "target_time", "minutes_until", "bikes_now",
         "docks_now", "p_bike", "p_dock", "method", ...}
"""
import logging
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Query

from api.deps import get_db
from bluebike.availability_calculation import (
    BadTargetTime,
    StationOffline,
    UnknownStation,
    predict_availability,
    save_prediction,
)
from bluebike.live import LiveFeedError

log = logging.getLogger(__name__)
router = APIRouter(prefix="/availability", tags=["availability (Part 3)"])


@router.get("")
def get_availability(
    station_id: str = Query(..., description="Trip-file station code, e.g. A32010"),
    target_time: str = Query(..., description="Arrival time later today (Boston local unless it has an offset)"),
    conn: sqlite3.Connection = Depends(get_db),
    save: bool = Query(True, description="Set false to preview without writing to predictions"),
):
    try:
        result = predict_availability(conn, station_id, target_time)
    except UnknownStation:
        raise HTTPException(status_code=404, detail=f"Unknown station '{station_id}'")
    except StationOffline:
        raise HTTPException(
            status_code=404,
            detail=f"Station '{station_id}' has no live bikes or docks right now; it may be out of service.",
        )
    except BadTargetTime as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except LiveFeedError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if save:
        result["prediction_id"] = save_prediction(conn, result)
    log.info("availability %s -> p_bike=%.3f p_dock=%.3f (%.0f min)",
             station_id, result["p_bike"], result["p_dock"], result["minutes_until"])
    return result
