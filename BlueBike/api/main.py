"""FastAPI server. Run from the repo root:

    uvicorn api.main:app --reload

Then open http://127.0.0.1:8000/docs to try every endpoint.
Each part of the project lives in its own router file so nobody edits the
same file at the same time.
"""
import logging

from fastapi import FastAPI

from api.routers import availability, forecast, history, stations
from bluebike.config import DB_PATH

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="Bluebikes Availability API")

app.include_router(stations.router)      # Part 0 (list) + Part 1 (status, explorer)
app.include_router(forecast.router)      # Part 2
app.include_router(availability.router)  # Part 3
app.include_router(history.router)       # Part 4


@app.get("/health")
def health():
    return {"status": "ok", "database": str(DB_PATH)}
