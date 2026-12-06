"""Part 2: demand forecast.

TODO (Part 2): GET /forecast?station_id=...&date=YYYY-MM-DD
    Returns expected departures and arrivals for each hour of that day:
    {"station_id": ..., "date": ..., "hours": [{"hour": 0, "departures": 1.2, "arrivals": 0.8}, ...]}
    Use bluebike.model.predict_rates() so the API and Part 3 share one model.
"""
import sqlite3
from datetime import date, datetime, time
from fastapi import APIRouter, Depends
from api.deps import get_db
from api.routers.stations import get_station
from bluebike.model import predict_rates

router = APIRouter(prefix="/forecast", tags=["forecast (Part 2)"])

@router.get("")
def get_forecast(station_id: str,date: date, conn: sqlite3.Connection = Depends(get_db),):
    """Expected departures and arrivals for each hour of one day at one station."""
    
    get_station(station_id, conn)
    hours = []
    
    for hour in range(24):
        date_time = datetime.combine(date, time(hour=hour))
        departures, arrivals = predict_rates(station_id,date_time)
        hours.append({"hour": hour, "departures": departures, "arrivals": arrivals})
    
    return {"station_id": station_id, "date": date, "hours": hours}