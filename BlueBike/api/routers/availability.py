"""Part 3: chance of finding a bike / a dock.

TODO (Part 3): GET /availability?station_id=...&target_time=ISO-datetime
    1. Validate: station exists (404). target_time must be after now and before
       midnight tonight, Boston time (422 otherwise, e.g. "We can only predict up
       to midnight tonight."). No historical fallback. See README, "Why we only
       predict the same day".
    2. Live count from bluebike.live.get_live_status(conn, station_id) (shared
       ~60 s cache; see CONTRACTS.md section 4) + bluebike.model.predict_rates()
       -> simulate the minutes until target_time -> p_bike, p_dock.
    3. Save the result to the `predictions` table.
    Returns {"station_id", "target_time", "bikes_now", "docks_now",
             "p_bike", "p_dock", "method"}
"""
from fastapi import APIRouter

router = APIRouter(prefix="/availability", tags=["availability (Part 3)"])
