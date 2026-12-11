"""Count the bikes arriving and leaving a station, minute by minute, and turn
that into two chances: is there a bike when the user gets there, and is there a
free dock.

TERMS USED IN THIS FILE
  slot        one place a bike can sit. `bikes + docks` right now = the slots
              the station can actually use (a dock out of service is not one).
              A station's slot count is fixed; that is its capacity.
  segment     (minutes, departures per hour, arrivals per hour). One piece of
              the wait, usually one clock hour, so rates can change across it.
  run         one simulated future — one pass of the loop. We make `n_sims` of
              them and report shares, so the answer is a frequency, not algebra.
  p_bike      share of runs with at least one bike when the user arrives.
  p_dock      share of runs with at least one free slot (empty dock) then.
  Poisson     the rule for "how many rides happen in this minute": a count whose
              average is (rides per hour / 60). Used because a ride in any one
              minute is a rare, independent event. See simulate_availability.
  seed        a number that fixes every random draw, so a rerun gives exactly
              the same answer. Tests pass one; the app leaves it None.
  rebalancing trucks that move bikes between stations. They are not rides, they
              are not in the trip data, and they are not in this model. That is
              why predictions stop at midnight: overnight the trucks move more
              bikes than riders do, so this model would be wrong by morning.

WHAT THIS FILE DOES NOT DO
  It never reads the database and never calls the API. Part 3 passes it counts
  and rates; Part 4's backtest passes it historical counts and rates. Same code,
  so the accuracy check measures the thing the app actually showed.
"""
from __future__ import annotations

import logging
from collections.abc import Callable, Iterable
from datetime import datetime, timedelta

import numpy as np

log = logging.getLogger(__name__)

Segment = tuple[float, float, float]  # (minutes, departures_per_hour, arrivals_per_hour)


def simulate_availability(
    bikes: int,
    docks: int,
    segments: Iterable[Segment],
    n_sims: int = 2000,
    seed: int | None = None,
    step_minutes: int = 1,
) -> tuple[float, float]:
    """Run the station forward `n_sims` times and return (p_bike, p_dock).

    Each minute, the number of rides leaving is drawn from a Poisson with mean
    departures_per_hour / 60, and rides arriving from one with mean
    arrivals_per_hour / 60. Two rules bound the result:

        a bike cannot leave if there are none      -> count never below 0
        a bike cannot arrive if every slot is used -> count never above `bikes + docks`

    Poisson is the right shape here because a ride in one particular minute is a
    rare event and riders act independently: a small chance of one ride, a much
    smaller chance of two, and so on. The average over the window is exact (the
    rates add); only the minute-to-minute spread is assumed. Real demand clusters
    — a train arriving puts several riders at a station in the same minute — so
    the true spread is a little wider than this.

    `step_minutes` > 1 draws one batch per step instead of per minute. Same total
    demand, but the 0..slots limit is applied once per step, so a station is
    slightly less likely to bounce off empty or full between checks. Keep it at
    1 for the number the app shows; a large backtest can use 5 to go ~3x faster.
    """
    bikes = max(int(bikes), 0)
    docks = max(int(docks), 0)
    slots = bikes + docks
    if slots == 0:
        log.info("station has no usable slots (bikes=0, docks=0); returning 0/0")
        return 0.0, 0.0

    departures_per_min, arrivals_per_min = _rates_per_minute(segments)
    if len(departures_per_min) == 0:
        return float(bikes >= 1), float(docks >= 1)

    rng = np.random.default_rng(seed)
    bike_counts = np.full(n_sims, bikes, dtype=np.int64)
    step = max(int(step_minutes), 1)

    for start in range(0, len(departures_per_min), step):
        leaving = rng.poisson(departures_per_min[start:start + step].sum(), n_sims)
        arriving = rng.poisson(arrivals_per_min[start:start + step].sum(), n_sims)
        bike_counts = np.clip(bike_counts + arriving - leaving, 0, slots)

    p_bike = float((bike_counts >= 1).mean())
    p_dock = float((bike_counts <= slots - 1).mean())
    log.debug("simulate bikes=%d docks=%d slots=%d minutes=%d n_sims=%d -> %.3f / %.3f",
              bikes, docks, slots, len(departures_per_min), n_sims, p_bike, p_dock)
    return p_bike, p_dock


def simulate(
    station_id: str,
    bikes_now: int,
    docks_now: int,
    start: datetime,
    target: datetime,
    n_sims: int = 500,
    step_minutes: int = 1,
    seed: int | None = None,
) -> tuple[float, float]:
    """Part 4's entry point: (p_bike, p_dock) for a station between two times.

    Same signature the Part 4 backtest calls. Rates come from Part 2's
    predict_rates(), so the backtest scores the model the app serves. 500 runs
    is the default because a backtest is hundreds of thousands of calls
    (standard error ~2.2 points); the app uses 2000 for its one answer.
    """
    segments = rate_segments(start, target, lambda dt: _rates_for(station_id, dt))
    return simulate_availability(bikes_now, docks_now, segments,
                                 n_sims=n_sims, seed=seed, step_minutes=step_minutes)


def rate_segments(
    start: datetime, target: datetime, rates_at: Callable[[datetime], tuple[float, float]]
) -> list[Segment]:
    """Cut the wait into whole clock hours and ask `rates_at` for each.

    `start` is "now" and `target` is when the user arrives, both Boston local,
    taken from the request. If the user is 50 minutes away at 10:20, this returns
    two segments: 40 minutes at the 10:00 rates, 10 minutes at the 11:00 rates.
    `rates_at` is Part 2's predict_rates, or a fixed pair in a test.
    """
    if target <= start:
        return []

    segments: list[Segment] = []
    clock = start
    while clock < target:
        next_hour = min(target, (clock + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0))
        departures, arrivals = rates_at(clock)
        segments.append(((next_hour - clock).total_seconds() / 60.0,
                         max(float(departures), 0.0), max(float(arrivals), 0.0)))
        clock = next_hour
    return segments


def _rates_for(station_id: str, when: datetime) -> tuple[float, float]:
    """Part 2's rates, imported here, so importing this module needs no model on disk."""
    from bluebike.model import predict_rates

    return predict_rates(station_id, when)


def _whole_minutes(segments: Iterable[Segment]) -> list[tuple[int, float, float]]:
    """Round each segment to whole minutes, keeping the total equal to the real wait."""
    out: list[tuple[int, float, float]] = []
    elapsed = 0.0
    for minutes, departures, arrivals in segments:
        elapsed += max(float(minutes), 0.0)
        count = int(round(elapsed)) - sum(m for m, _, _ in out)
        if count > 0:
            out.append((count, departures, arrivals))
    return out


def _rates_per_minute(segments: Iterable[Segment]) -> tuple[np.ndarray, np.ndarray]:
    """One (departures, arrivals) rate per whole minute, for the simulation loop."""
    whole = _whole_minutes(segments)
    departures = np.repeat([d / 60.0 for _, d, _ in whole], [m for m, _, _ in whole])
    arrivals = np.repeat([a / 60.0 for _, _, a in whole], [m for m, _, _ in whole])
    return departures, arrivals
