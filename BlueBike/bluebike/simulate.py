"""Simulate how a station's bike count drifts between now and the target time.

Pure maths, no database and no network, so Part 4's accuracy check can rerun
the same simulation on historical snapshots and get the same kind of number
Part 3 showed the user.

Model: a birth-death process on the number of bikes. Over each minute the
station gains `arrivals_per_hour / 60` bikes and loses `departures_per_hour / 60`
bikes, both Poisson. The count cannot go below 0 (no bikes to take) or above
`bikes + docks` (no free dock to return to). Rebalancing trucks are not in the
trip data, so they are not in here either.

    bikes_now, docks_now -> a distribution over bike counts at the target time
    p_bike = share of runs with at least one bike
    p_dock = share of runs with at least one free dock
"""
from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from datetime import datetime, timedelta

import numpy as np

Segment = tuple[float, float, float]  # (minutes, departures_per_hour, arrivals_per_hour)


def simulate_availability(
    bikes: int,
    docks: int,
    segments: Iterable[Segment],
    n_sims: int = 2000,
    seed: int | None = None,
    step_minutes: int = 1,
) -> tuple[float, float]:
    """Run the process forward and return (p_bike, p_dock).

    `bikes` / `docks` are the live counts now. `segments` is a sequence of
    (minutes, departures_per_hour, arrivals_per_hour) covering the time until
    the user arrives; passing one segment per hour lets the rates change as the
    day goes on. `n_sims` runs give a standard error of at most ~1.1 percentage
    points at p=0.5 (0.5/sqrt(n_sims)).

    `step_minutes` > 1 draws one Poisson batch per step instead of per minute.
    The total demand over the window is the same (Poisson counts add), but the
    0..slots cap is applied once per step, so a station can be slightly less
    likely to bounce off empty/full between checks. Keep it at 1 for the numbers
    the app shows; Part 4 may use 5 to run a large backtest in reasonable time.
    """
    bikes = max(int(bikes), 0)
    docks = max(int(docks), 0)
    slots = bikes + docks
    if slots == 0:
        return 0.0, 0.0

    padded = _padded(segments)
    if not padded:
        return float(bikes >= 1), float(docks >= 1)

    dep_pm = np.repeat([d / 60.0 for _, d, _ in padded], [m for m, _, _ in padded])
    arr_pm = np.repeat([a / 60.0 for _, _, a in padded], [m for m, _, _ in padded])

    step = max(int(step_minutes), 1)
    rng = np.random.default_rng(seed)
    b = np.full(n_sims, bikes, dtype=np.int64)
    for start in range(0, len(dep_pm), step):
        departures = rng.poisson(dep_pm[start:start + step].sum(), n_sims)
        arrivals = rng.poisson(arr_pm[start:start + step].sum(), n_sims)
        b = np.clip(b + arrivals - departures, 0, slots)

    return float((b >= 1).mean()), float((b <= slots - 1).mean())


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

    Same signature the Part 4 backtest calls: station_id, the counts at `start`,
    then `start` and `target` as Boston-local datetimes. Rates come from Part 2's
    predict_rates(), so the backtest scores exactly the model the app serves.

    500 runs is the default here because a full backtest is hundreds of thousands
    of calls (standard error ~2.2 points); the app uses 2000 for its one number.
    """
    from bluebike.model import predict_rates

    segments = rate_segments(start, target, lambda dt: predict_rates(station_id, dt))
    return simulate_availability(bikes_now, docks_now, segments, n_sims=n_sims,
                                 seed=seed, step_minutes=step_minutes)


def rate_segments(
    start: datetime, target: datetime, rates_at: Callable[[datetime], tuple[float, float]]
) -> list[Segment]:
    """Split [start, target) into whole-hour pieces, asking `rates_at` for each.

    `rates_at(dt)` returns (departures_per_hour, arrivals_per_hour) for the hour
    containing `dt` — i.e. bluebike.model.predict_rates, or a fixed pair in a test.
    """
    if target <= start:
        return []
    segments: list[Segment] = []
    t = start
    while t < target:
        nxt = min(target, (t + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0))
        dep, arr = rates_at(t)
        segments.append(((nxt - t).total_seconds() / 60.0, max(float(dep), 0.0), max(float(arr), 0.0)))
        t = nxt
    return segments


def _padded(segments: Iterable[Segment]) -> list[tuple[int, float, float]]:
    """Round each segment to whole minutes so the total stays right."""
    out: list[tuple[int, float, float]] = []
    total = 0.0
    for minutes, dep, arr in segments:
        total += max(float(minutes), 0.0)
        n = int(round(total)) - sum(m for m, _, _ in out)
        if n > 0:
            out.append((n, dep, arr))
    return out


def expected_count_change(segments: Sequence[Segment]) -> float:
    """Expected net bikes gained over the segments; handy for logs and tests."""
    return sum(m * (a - d) / 60.0 for m, d, a in segments)
