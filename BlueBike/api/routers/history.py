"""Part 4: prediction history and accuracy.

TODO (Part 4): GET /history?station_id=...&start=...&end=...
    Past rows from the `predictions` table, newest first. For predictions whose
    target_time has passed, attach what actually happened: the snapshot in
    status_snapshots closest to target_time (bikes > 0? docks > 0?).

TODO (Part 4): GET /history/accuracy
    Calibration summary, e.g. "when we predicted 70-80%, the station had a
    bike 74% of the time", grouped into probability buckets.
"""
from fastapi import APIRouter

router = APIRouter(prefix="/history", tags=["history (Part 4)"])
