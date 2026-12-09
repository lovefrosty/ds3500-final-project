"""Part 4: Accuracy check. Are our "% chance of a bike" predictions right?

We test on the past (a "backtest"). We have station counts about every
10 minutes from Oct 7 to Dec 3. So we can pretend it's a past moment,
predict like the app would, then look up what really happened.

This file has the building blocks, the backtest itself, and the summary
math (score, calibration, busy vs. quiet stations).
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from bluebike.config import TIMEZONE

BOSTON = ZoneInfo(TIMEZONE)

# How far ahead we test, in minutes: 30 min, 1 hour, 3, 6 and 12 hours
HORIZONS_MINUTES = [30, 60, 180, 360, 720]

# Snapshots are about 10 minutes apart. To find "what happened at 3:00pm",
# we accept the closest snapshot up to 10 minutes before or after.
MATCH_WINDOW_MINUTES = 10


# ---------------------------------------------------------------------------
# Time helpers. The database stores times as UTC text like
# "2026-11-04T19:00:00Z". These turn that text into real datetimes and back.
# ---------------------------------------------------------------------------
def parse_utc(text: str) -> datetime:
    """'2026-11-04T19:00:00Z' -> a datetime that knows it's in UTC."""
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def to_utc_text(moment: datetime) -> str:
    """A datetime (any time zone) -> '2026-11-04T19:00:00Z' in UTC."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def same_boston_day(start_utc: datetime, target_utc: datetime) -> bool:
    """True if both moments fall on the same calendar day in Boston.

    The app only predicts until midnight tonight (Boston time), because
    overnight rebalancing trucks break the model. The backtest follows the
    same rule. We compare Boston dates, not UTC dates: 7pm in Boston is
    already the next day in UTC.
    """
    return start_utc.astimezone(BOSTON).date() == target_utc.astimezone(BOSTON).date()


# ---------------------------------------------------------------------------
# "What really happened": the snapshot closest to a moment
# ---------------------------------------------------------------------------
def snapshot_near(
    conn: sqlite3.Connection,
    station_id: str,
    when_utc: datetime,
    window_minutes: int = MATCH_WINDOW_MINUTES,
) -> dict | None:
    """The station's snapshot closest to when_utc, or None if there isn't one nearby.

    Returns {"ts", "bikes", "docks"}. None means a gap in the data (coverage
    gets thinner after about Nov 22), and the backtest skips that test.

    The times are text, but because they all have the same format
    ('YYYY-MM-DDTHH:MM:SSZ'), comparing the text gives the same order as
    comparing the times. That's why BETWEEN works here.
    """
    earliest = to_utc_text(when_utc - timedelta(minutes=window_minutes))
    latest = to_utc_text(when_utc + timedelta(minutes=window_minutes))

    rows = conn.execute(
        """
        SELECT ts, bikes, docks FROM status_snapshots
        WHERE station_id = ? AND ts BETWEEN ? AND ?
        """,
        (station_id, earliest, latest),
    ).fetchall()

    if not rows:
        return None

    # Several snapshots can fall in the window; keep the one closest in time
    closest = min(rows, key=lambda row: abs((parse_utc(row["ts"]) - when_utc).total_seconds()))
    return {"ts": closest["ts"], "bikes": closest["bikes"], "docks": closest["docks"]}


# ---------------------------------------------------------------------------
# The baseline: the simple guess our model has to beat
# ---------------------------------------------------------------------------
def baseline_guess(bikes_now: int, docks_now: int) -> tuple[float, float]:
    """"What you see now is what you'll get."

    If there's a bike now, guess 100% there'll be one later; if not, 0%.
    Same for docks. If our model can't beat this, it isn't adding anything.
    Returns (p_bike, p_dock).
    """
    p_bike = 1.0 if bikes_now > 0 else 0.0
    p_dock = 1.0 if docks_now > 0 else 0.0
    return p_bike, p_dock


# ---------------------------------------------------------------------------
# A stand-in for Patty's simulation, until hers is merged
# ---------------------------------------------------------------------------
def stand_in_simulate(station_id, bikes_now, docks_now, start_dt, target_dt, runs=1000):
    """TEMPORARY. Same inputs and outputs as Patty's simulate() will have.

    It isn't a real model: it starts from the baseline guess and fades toward
    50/50 the further ahead you look (halfway every 3 hours). It only exists
    so the backtest, summary, endpoint and page can be built and tested now.
    Returns (p_bike, p_dock).
    """
    minutes_ahead = (target_dt - start_dt).total_seconds() / 60
    fade = 0.5 ** (minutes_ahead / 180)
    base_bike, base_dock = baseline_guess(bikes_now, docks_now)
    p_bike = 0.5 + (base_bike - 0.5) * fade
    p_dock = 0.5 + (base_dock - 0.5) * fade
    return p_bike, p_dock


def get_simulation():
    """Use Patty's simulate() if it's been merged, otherwise the stand-in.

    Returns (function, method_name). method_name is saved with each result,
    so we always know which simulation produced it.
    """
    try:
        from bluebike.simulate import simulate
        return simulate, "simulate"
    except ImportError:
        return stand_in_simulate, "stand-in"


# ---------------------------------------------------------------------------
# The backtest
# ---------------------------------------------------------------------------
def choose_start_times(first_day, last_day, every_hours=3, first_hour=6, last_hour=21):
    """The pretend "now" moments to test from, as UTC datetimes.

    Every `every_hours` hours from first_hour to last_hour (Boston time), on
    every day from first_day to last_day. With the defaults that's 6am, 9am,
    12pm, 3pm, 6pm and 9pm each day. We build the times in Boston time first,
    so daylight saving time (Nov 1) is handled for us.
    """
    start_times = []
    day = first_day
    while day <= last_day:
        for hour in range(first_hour, last_hour + 1, every_hours):
            boston_time = datetime(day.year, day.month, day.day, hour, tzinfo=BOSTON)
            start_times.append(boston_time.astimezone(timezone.utc))
        day = day + timedelta(days=1)
    return start_times


def run_backtest(conn, simulate_fn, start_times, station_ids):
    """Run every test and return one dictionary per test.

    For each station and start time:
      1. The snapshot at the start time is our pretend "live count".
         Skip it if the station was out of service (0 bikes and 0 docks),
         because the app doesn't make a prediction then either.
      2. For each horizon (30 min ... 12 h), skip it if the target time is
         past midnight in Boston (same rule as the app).
      3. Ask the simulation and the baseline for their % chances.
      4. Look up what really happened at the target time.
    Tests with no snapshot near the start or the target are skipped.
    """
    results = []
    for station_id in station_ids:
        for start_utc in start_times:
            now = snapshot_near(conn, station_id, start_utc)
            if now is None:
                continue  # no data at the start: can't test from here
            if now["bikes"] + now["docks"] == 0:
                continue  # out of service: the app says "station offline", not a %, so nothing to test

            # Count from the time of the snapshot we actually used (it can be a
            # few minutes off the planned time), so "1 hour ahead" really is 1 hour.
            start_actual = parse_utc(now["ts"])

            for horizon in HORIZONS_MINUTES:
                target_utc = start_actual + timedelta(minutes=horizon)
                if not same_boston_day(start_actual, target_utc):
                    continue  # crosses midnight: the app wouldn't predict this

                later = snapshot_near(conn, station_id, target_utc)
                if later is None:
                    continue  # gap in the data: no way to check

                p_bike, p_dock = simulate_fn(
                    station_id, now["bikes"], now["docks"],
                    start_actual.astimezone(BOSTON), target_utc.astimezone(BOSTON),
                )
                base_bike, base_dock = baseline_guess(now["bikes"], now["docks"])

                results.append({
                    "station_id": station_id,
                    "start_time": now["ts"],
                    "target_time": to_utc_text(target_utc),
                    "horizon_min": horizon,
                    "bikes_now": now["bikes"],
                    "docks_now": now["docks"],
                    "p_bike": float(p_bike),
                    "p_dock": float(p_dock),
                    "base_p_bike": base_bike,
                    "base_p_dock": base_dock,
                    "had_bike": 1 if later["bikes"] > 0 else 0,
                    "had_dock": 1 if later["docks"] > 0 else 0,
                })
    return results


def save_results(conn, results, method):
    """Replace all saved backtest results with these ones.

    Deleting first means running the backtest again gives a fresh set
    instead of duplicates.
    """
    rows = []
    for r in results:
        rows.append((
            r["station_id"], r["start_time"], r["target_time"], r["horizon_min"],
            r["bikes_now"], r["docks_now"], r["p_bike"], r["p_dock"],
            r["base_p_bike"], r["base_p_dock"], r["had_bike"], r["had_dock"], method,
        ))
    with conn:  # one transaction: all saved or none
        conn.execute("DELETE FROM backtest_results")
        conn.executemany(
            """
            INSERT INTO backtest_results (
                station_id, start_time, target_time, horizon_min,
                bikes_now, docks_now, p_bike, p_dock,
                base_p_bike, base_p_dock, had_bike, had_dock, method
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
    return len(rows)


# ---------------------------------------------------------------------------
# Summary math: how good were the predictions?
# kind is "bike" (chance of >= 1 bike) or "dock" (chance of >= 1 empty dock).
# ---------------------------------------------------------------------------
KINDS = ["bike", "dock"]


def load_results(conn, station_id=None, horizon_min=None):
    """The saved backtest results as a DataFrame, optionally for one station and/or horizon."""
    query = "SELECT * FROM backtest_results WHERE 1 = 1"
    params = []
    if station_id is not None:
        query += " AND station_id = ?"
        params.append(station_id)
    if horizon_min is not None:
        query += " AND horizon_min = ?"
        params.append(horizon_min)
    return pd.read_sql_query(query, conn, params=params)


def score(probabilities, outcomes):
    """How far off the % chances were, on average (the Brier score). Lower is better.

    For each test: (chance we gave - what happened)^2, where what happened is
    1 (yes) or 0 (no). Saying 80% and it happens costs (0.8 - 1)^2 = 0.04.
    Saying 80% and it doesn't costs (0.8 - 0)^2 = 0.64. So confident wrong
    answers are punished hardest. For the baseline, which only ever says
    0% or 100%, the score is simply how often it was wrong.
    """
    return float(((probabilities - outcomes) ** 2).mean())


def calibration(probabilities, outcomes):
    """Group the predictions into 10% buckets and check each bucket against reality.

    Example row: {"bucket": "70-80%", "predicted": 0.75, "actual": 0.74, "tests": 812}
    means: the 812 times we said 70-80%, there really was a bike 74% of the time.
    If predicted and actual are close in every bucket, our % chances can be trusted.
    """
    data = pd.DataFrame({"p": probabilities, "happened": outcomes})
    # 0.73 -> bucket 7 (70-80%). clip() puts exactly 100% into the top bucket (90-100%).
    data["bucket"] = (data["p"] * 10).clip(upper=9.999).astype(int)

    rows = []
    for bucket, group in data.groupby("bucket"):
        rows.append({
            "bucket": f"{bucket * 10}-{bucket * 10 + 10}%",
            "predicted": round(float(group["p"].mean()), 3),
            "actual": round(float(group["happened"].mean()), 3),
            "tests": int(len(group)),
        })
    return rows


# busy_station_ids() reads all of hourly_flows (~6 million rows, 2-5 s on the
# full database), but the answer only changes when build_flows.py is rerun.
# So we keep it per database file, like predict_rates() keeps the model:
# after rebuilding hourly_flows, restart the API.
_busy_by_database: dict[str, set[str]] = {}


def busy_station_ids(conn):
    """The busier half of the stations, by average trips (departures + arrivals) per hour."""
    database_file = conn.execute("PRAGMA database_list").fetchone()[2]  # "" if in memory
    if database_file in _busy_by_database:
        return _busy_by_database[database_file]

    activity = pd.read_sql_query(
        """
        SELECT station_id, AVG(departures + arrivals) AS trips_per_hour
        FROM hourly_flows GROUP BY station_id
        """,
        conn,
    )
    middle = activity["trips_per_hour"].median()
    busy = set(activity.loc[activity["trips_per_hour"] > middle, "station_id"])
    if database_file:
        _busy_by_database[database_file] = busy
    return busy


def accuracy_report(conn, kind="bike", station_id=None, horizon_min=None):
    """Everything about one slice of the results: one station and/or one horizon, or all.

    Returns None if there are no results for that slice (for example, the
    backtest hasn't been run yet).
    """
    results = load_results(conn, station_id, horizon_min)
    if len(results) == 0:
        return None

    predicted = results[f"p_{kind}"]
    baseline = results[f"base_p_{kind}"]
    happened = results[f"had_{kind}"]
    model_score = score(predicted, happened)
    baseline_score = score(baseline, happened)

    return {
        "kind": kind,
        "station_id": station_id,
        "horizon_min": horizon_min,
        "method": results["method"].iloc[0],
        "tests": int(len(results)),
        "actual_rate": round(float(happened.mean()), 3),   # how often there really was one
        "model_score": round(model_score, 4),
        "baseline_score": round(baseline_score, 4),
        "model_beats_baseline": model_score < baseline_score,
        "calibration": calibration(predicted, happened),
    }


def accuracy_summary(conn, kind="bike"):
    """The big picture: scores by horizon, and busy vs. quiet stations.

    Returns None if the backtest hasn't been run yet.
    """
    results = load_results(conn)
    if len(results) == 0:
        return None

    def scores_for(group):
        return {
            "tests": int(len(group)),
            "model_score": round(score(group[f"p_{kind}"], group[f"had_{kind}"]), 4),
            "baseline_score": round(score(group[f"base_p_{kind}"], group[f"had_{kind}"]), 4),
        }

    by_horizon = []
    for horizon, group in results.groupby("horizon_min"):
        by_horizon.append({"horizon_min": int(horizon), **scores_for(group)})

    busy = busy_station_ids(conn)
    results["group"] = results["station_id"].apply(lambda sid: "busy" if sid in busy else "quiet")
    busy_vs_quiet = []
    for name in ["busy", "quiet"]:
        group = results[results["group"] == name]
        if len(group) > 0:
            busy_vs_quiet.append({
                "group": name,
                "stations": int(group["station_id"].nunique()),
                **scores_for(group),
            })

    return {
        "kind": kind,
        "method": results["method"].iloc[0],
        "tests": int(len(results)),
        "by_horizon": by_horizon,
        "busy_vs_quiet": busy_vs_quiet,
    }
