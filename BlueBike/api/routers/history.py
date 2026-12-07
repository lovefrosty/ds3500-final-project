"""Part 4: Accuracy check. Are our % chances right?

GET /accuracy?kind=bike&station_id=A32010&horizon_min=60
    How accurate the predictions were for one slice: all stations or one,
    every horizon or one. Returns our score, the baseline's score, and the
    calibration table ("when we said 70-80%, there was a bike 74% of the time").

GET /accuracy/summary?kind=bike
    The big picture: scores for each horizon, and busy vs. quiet stations.

kind is "bike" (chance of finding a bike) or "dock" (chance of an empty dock).
Both endpoints read the backtest_results table, filled by
scripts/run_backtest.py. The file keeps its old name because api/main.py
already loads it; only the web address changed to /accuracy (see README).
"""
import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException

from api.deps import get_db
from api.routers.stations import get_station
from bluebike.accuracy import HORIZONS_MINUTES, accuracy_report, accuracy_summary

router = APIRouter(prefix="/accuracy", tags=["accuracy (Part 4)"])

NO_RESULTS = (
    "No backtest results for this selection. "
    "If you haven't yet, run: python scripts/run_backtest.py"
)


@router.get("")
def get_accuracy(
    kind: Literal["bike", "dock"] = "bike",
    station_id: str | None = None,
    horizon_min: int | None = None,
    conn: sqlite3.Connection = Depends(get_db),
):
    """Scores and calibration for all stations or one, every horizon or one."""
    # kind must be "bike" or "dock": FastAPI checks that for us (422 otherwise)
    if horizon_min is not None and horizon_min not in HORIZONS_MINUTES:
        raise HTTPException(status_code=422, detail=f"horizon_min must be one of {HORIZONS_MINUTES}")
    if station_id is not None:
        get_station(station_id, conn)  # 404 if the station doesn't exist

    report = accuracy_report(conn, kind, station_id, horizon_min)
    if report is None:
        raise HTTPException(status_code=404, detail=NO_RESULTS)
    return report


@router.get("/summary")
def get_accuracy_summary(
    kind: Literal["bike", "dock"] = "bike",
    conn: sqlite3.Connection = Depends(get_db),
):
    """Scores by horizon, and busy vs. quiet stations."""
    summary = accuracy_summary(conn, kind)
    if summary is None:
        raise HTTPException(status_code=404, detail=NO_RESULTS)
    return summary
