"""Part 3: turn "I want to be at station X at time T" into two probabilities.

Same day only, from now until midnight tonight (Boston time): the simulation
assumes riders are the only thing moving bikes, and overnight the rebalancing
trucks (invisible in the trip data) dominate. Outside that window the answer
is a 422, not a guess.

    live count (bluebike.live) + Part 2's rates -> simulate -> p_bike, p_dock

The simulation itself lives in bluebike/simulate.py so Part 4 can reuse it.
"""
from __future__ import annotations

import logging
import sqlite3
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from bluebike.live import get_live_status
from bluebike.simulate import rate_segments, simulate_availability

log = logging.getLogger(__name__)

BOSTON = ZoneInfo("America/New_York")


class UnknownStation(LookupError):
    """station_id is not in the stations table -> HTTP 404."""


class StationOffline(LookupError):
    """The live feed does not list this station right now -> HTTP 404."""


class BadTargetTime(ValueError):
    """target_time is unparseable or in the past -> HTTP 422."""


class TargetNotToday(BadTargetTime):
    """target_time is past midnight tonight -> HTTP 422."""


def parse_target_time(value: str) -> tuple[datetime, datetime]:
    """Parse an ISO target time into (UTC, Boston local).

    A value with no offset is Boston local time, which is what the Streamlit
    page sends. Values with 'Z' or an offset are converted.
    """
    text = value.strip()
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError as exc:
        raise BadTargetTime(
            f"target_time must be an ISO datetime like 2026-12-04T18:30, got {value!r}"
        ) from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=BOSTON)
    utc = dt.astimezone(timezone.utc)
    return utc, utc.astimezone(BOSTON)


def _now() -> datetime:
    """Current UTC time; tests replace this to freeze the clock."""
    return datetime.now(timezone.utc)


def midnight_after(day: date) -> datetime:
    """Start of the next Boston day, as an aware datetime (handles DST)."""
    return datetime.combine(day + timedelta(days=1), time.min, tzinfo=BOSTON)


def predict_availability(
    conn: sqlite3.Connection,
    station_id: str,
    target_time: str | datetime,
    *,
    n_sims: int = 2000,
    live: dict | None = None,
    rates_at=None,
    now: datetime | None = None,
) -> dict:
    """Everything the API needs for one availability question.

    Pass `live` and `rates_at` in tests to avoid the network and Part 2's model.
    Raises UnknownStation / StationOffline (404), BadTargetTime / TargetNotToday
    (422) and bluebike.live.LiveFeedError (503, feed down).
    """
    station = conn.execute(
        "SELECT station_id, name, capacity FROM stations WHERE station_id = ?",
        (station_id,),
    ).fetchone()
    if station is None:
        raise UnknownStation(station_id)

    if isinstance(target_time, str):
        target_utc, target_local = parse_target_time(target_time)
    elif target_time.tzinfo is None:  # a naive datetime is Boston local too
        target_utc, target_local = parse_target_time(target_time.isoformat())
    else:
        target_utc = target_time.astimezone(timezone.utc)
        target_local = target_utc.astimezone(BOSTON)

    now_utc = now or _now()
    now_local = now_utc.astimezone(BOSTON)
    if target_utc <= now_utc:
        raise BadTargetTime("target_time must be in the future")
    closes = midnight_after(now_local.date()).astimezone(timezone.utc)
    if target_utc >= closes:
        log.info("%s: %s is past midnight tonight (%s); refusing", station_id,
                 target_local.strftime("%H:%M"), closes.astimezone(BOSTON).isoformat())
        raise TargetNotToday("We can only predict up to midnight tonight (Boston time).")

    if live is None:
        live = get_live_status(conn, station_id)
        if live is None:
            log.warning("%s: not in the live GBFS feed; cannot predict right now", station_id)
            raise StationOffline(station_id)
        log.debug("%s: live %d bikes / %d docks (fetched %s)", station_id,
                  live["bikes"], live["docks"], live.get("fetched_at"))

    # Zero bikes and zero docks is a station that is closed, not one that is
    # about to run out: there is nothing to simulate. Answer 404, not "0%".
    if int(live["bikes"]) + int(live["docks"]) == 0:
        log.warning("%s: live feed reports 0 bikes and 0 docks; treating as out of service",
                    station_id)
        raise StationOffline(station_id)

    from bluebike.model import predict_rates  # Part 2's contract

    if rates_at is None:
        def default_rates_at(dt):
            return predict_rates(station_id, dt)
        rates_at = default_rates_at

    segments = rate_segments(now_local, target_local, rates_at)
    p_bike, p_dock = simulate_availability(
        live["bikes"], live["docks"], segments, n_sims=n_sims
    )

    # A station that is not renting/returning cannot give/take a bike at all.
    if not live.get("is_renting", 1):
        p_bike = 0.0
    if not live.get("is_returning", 1):
        p_dock = 0.0

    dep, arr = rates_at(now_local)
    log.info("%s: %d bikes / %d docks now, %.0f min ahead -> p_bike=%.3f p_dock=%.3f",
             station_id, live["bikes"], live["docks"],
             (target_utc - now_utc).total_seconds() / 60.0, p_bike, p_dock)
    return {
        "station_id": station_id,
        "name": station["name"],
        "target_time": target_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "minutes_until": int(round((target_utc - now_utc).total_seconds() / 60)),
        "n_sims": n_sims,
        "bikes_now": int(live["bikes"]),
        "docks_now": int(live["docks"]),
        "p_bike": round(p_bike, 4),
        "p_dock": round(p_dock, 4),
        "method": "live+model",
        "departures_per_hour": round(float(dep), 3),
        "arrivals_per_hour": round(float(arr), 3),
    }


def save_prediction(conn: sqlite3.Connection, result: dict) -> int:
    """Write one row to `predictions`; returns its id."""
    cur = conn.execute(
        """INSERT INTO predictions
           (created_at, station_id, target_time, bikes_now, docks_now, p_bike, p_dock, method)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            result["station_id"],
            result["target_time"],
            result["bikes_now"],
            result["docks_now"],
            result["p_bike"],
            result["p_dock"],
            result["method"],
        ),
    )
    conn.commit()
    return int(cur.lastrowid or 0)
