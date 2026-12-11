"""The model interface shared by Part 2 (builds it) and Part 3 (uses it).

CONTRACT (don't change the signature without telling the group):

    predict_rates(station_id: str, target_dt: datetime) -> tuple[float, float]
        Returns (departures_per_hour, arrivals_per_hour) expected at that
        station around that time. target_dt is Boston local time.

THE MODEL (the `rate_model` table, built by scripts/train_model.py)

    For each station, day of week and hour: the average number of bikes that
    left and arrived in that hour, over all the weeks of trip history.
    "MIT, Tuesdays, 8am" -> the average of every past Tuesday 8am at MIT.

    A station with no trip history (e.g. a new one) gets the average of all
    stations for that day and hour instead.

    That's the whole model. No adjustment for month or season yet.

The table is read from the database once, the first time it's needed, so
restart the API after retraining. Until the table has rows, this returns
fixed PLACEHOLDER numbers so the rest of the app still runs.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime
from functools import lru_cache

from bluebike.db import get_connection

PLACEHOLDER_RATES = (4.0, 2.0)  # (departures/hr, arrivals/hr)

STATION_RATES_SQL = "SELECT station_id, day_of_week, hour, departures, arrivals FROM rate_model"
CITY_RATES_SQL = """
    SELECT day_of_week, hour, AVG(departures) AS departures, AVG(arrivals) AS arrivals
    FROM rate_model
    GROUP BY day_of_week, hour
"""


def read_model(conn: sqlite3.Connection) -> dict | None:
    """Read the rate_model table into memory; None if it's empty (not trained yet).

    model["station"][(station_id, day_of_week, hour)] -> (departures, arrivals)
    model["city"][(day_of_week, hour)]                -> (departures, arrivals)
    """
    station = {(r["station_id"], r["day_of_week"], r["hour"]): (r["departures"], r["arrivals"])
               for r in conn.execute(STATION_RATES_SQL)}
    if not station:
        return None
    city = {(r["day_of_week"], r["hour"]): (r["departures"], r["arrivals"])
            for r in conn.execute(CITY_RATES_SQL)}
    return {"station": station, "city": city}


@lru_cache(maxsize=1)
def load_model() -> dict | None:
    """The model from the project database, read once and then kept in memory."""
    conn = get_connection()
    try:
        return read_model(conn)
    finally:
        conn.close()


def lookup_rates(model: dict, station_id: str, day_of_week: int, hour: int) -> tuple[float, float]:
    """(departures, arrivals) per hour. day_of_week: Monday = 0 ... Sunday = 6."""
    rates = model["station"].get((station_id, day_of_week, hour))
    if rates is None:  # station has no history: use the all-stations average
        rates = model["city"][(day_of_week, hour)]
    return rates


def predict_rates(station_id: str, target_dt: datetime) -> tuple[float, float]:
    model = load_model()
    if model is None:
        return PLACEHOLDER_RATES
    dep, arr = lookup_rates(model, station_id, target_dt.weekday(), target_dt.hour)
    return max(0.0, float(dep)), max(0.0, float(arr))
