"""Part 3: chance of finding a bike / a dock.

TODO (Part 3): GET /availability?station_id=...&target_time=ISO-datetime
    1. Validate: station exists (404), target_time is in the future (422).
    2. Within ~3 hours: live counts (bluebike.gbfs) + bluebike.model.predict_rates()
       -> simulate the minutes until target_time -> p_bike, p_dock.
       Further out: fall back to historical rates from status_snapshots.
    3. Save the result to the `predictions` table.
    Returns {"station_id", "target_time", "bikes_now", "docks_now",
             "p_bike", "p_dock", "method"}
"""
from fastapi import APIRouter

router = APIRouter(prefix="/availability", tags=["availability (Part 3)"])
