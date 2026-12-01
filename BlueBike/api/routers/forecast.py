"""Part 2: demand forecast.

TODO (Part 2): GET /forecast?station_id=...&date=YYYY-MM-DD
    Returns expected departures and arrivals for each hour of that day:
    {"station_id": ..., "date": ..., "hours": [{"hour": 0, "departures": 1.2, "arrivals": 0.8}, ...]}
    Use bluebike.model.predict_rates() so the API and Part 3 share one model.
"""
from fastapi import APIRouter

router = APIRouter(prefix="/forecast", tags=["forecast (Part 2)"])
