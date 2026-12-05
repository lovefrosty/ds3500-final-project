"""Part 4 tests: Accuracy check."""
from datetime import datetime, timezone

import pytest

from datetime import date

from bluebike.accuracy import (
    baseline_guess, choose_start_times, parse_utc, run_backtest, same_boston_day,
    save_results, snapshot_near, stand_in_simulate, to_utc_text,
)
from bluebike.db import get_connection


def utc(text):
    return parse_utc(text)


@pytest.fixture
def conn(tmp_path):
    """A temporary database with a few snapshots for station A32010 on Nov 4, 2026.

    Boston is UTC-5 in November, so 19:00Z is 2:00pm in Boston.
    """
    conn = get_connection(tmp_path / "test.db")
    rows = [
        ("A32010", "2026-11-04T19:00:00Z", 5, 10),   # 2:00pm: 5 bikes, 10 docks
        ("A32010", "2026-11-04T19:10:00Z", 4, 11),   # 2:10pm
        ("A32010", "2026-11-04T20:02:00Z", 0, 15),   # 3:02pm: no bikes left
        # nothing between 20:02 and 22:00: a gap in the data
        ("A32010", "2026-11-04T22:00:00Z", 2, 13),   # 5:00pm
    ]
    conn.executemany(
        "INSERT INTO status_snapshots (station_id, ts, bikes, docks) VALUES (?, ?, ?, ?)", rows
    )
    conn.commit()
    yield conn
    conn.close()


def test_time_text_round_trip():
    moment = utc("2026-11-04T19:00:00Z")
    assert moment.tzinfo == timezone.utc
    assert to_utc_text(moment) == "2026-11-04T19:00:00Z"


def test_snapshot_near_picks_the_closest_one(conn):
    # 3:00pm Boston = 20:00Z. The 20:02 snapshot (2 min away) wins.
    snap = snapshot_near(conn, "A32010", utc("2026-11-04T20:00:00Z"))
    assert snap == {"ts": "2026-11-04T20:02:00Z", "bikes": 0, "docks": 15}


def test_snapshot_near_returns_none_in_a_gap(conn):
    # 4:00pm Boston = 21:00Z: nearest snapshots are an hour away
    assert snapshot_near(conn, "A32010", utc("2026-11-04T21:00:00Z")) is None


def test_snapshot_near_returns_none_for_other_station(conn):
    assert snapshot_near(conn, "B32002", utc("2026-11-04T19:00:00Z")) is None


def test_same_boston_day_uses_boston_midnight_not_utc():
    start = utc("2026-11-04T23:30:00Z")  # 6:30pm Boston, Nov 4
    # 04:30Z on Nov 5 is still 11:30pm on Nov 4 in Boston: same day
    assert same_boston_day(start, utc("2026-11-05T04:30:00Z"))
    # 05:30Z on Nov 5 is 12:30am on Nov 5 in Boston: next day
    assert not same_boston_day(start, utc("2026-11-05T05:30:00Z"))


def test_baseline_guess():
    assert baseline_guess(bikes_now=3, docks_now=0) == (1.0, 0.0)
    assert baseline_guess(bikes_now=0, docks_now=7) == (0.0, 1.0)


# --- The backtest ---

def fake_simulate(station_id, bikes_now, docks_now, start_dt, target_dt, runs=1000):
    """Always says 70% for a bike and 90% for a dock, so results are easy to check."""
    return 0.7, 0.9


def test_choose_start_times_handles_daylight_saving():
    # Oct 7 (before Nov 1) Boston is UTC-4; Nov 4 (after) it's UTC-5
    october = choose_start_times(date(2026, 10, 7), date(2026, 10, 7))
    november = choose_start_times(date(2026, 11, 4), date(2026, 11, 4))
    assert len(october) == 6  # 6am, 9am, 12pm, 3pm, 6pm, 9pm
    assert to_utc_text(october[0]) == "2026-10-07T10:00:00Z"   # 6am Boston
    assert to_utc_text(november[0]) == "2026-11-04T11:00:00Z"  # 6am Boston


def test_run_backtest_checks_what_really_happened(conn):
    # Start at 2:00pm Boston (19:00Z): 5 bikes, 10 docks.
    #   30 min -> 2:30pm: no snapshot within 10 min -> skipped
    #   1 h    -> 3:00pm: the 3:02pm snapshot has 0 bikes
    #   3 h    -> 5:00pm: the 5:00pm snapshot has 2 bikes
    #   6 h    -> 8:00pm: no snapshot -> skipped
    #   12 h   -> 2:00am: past midnight -> skipped
    results = run_backtest(conn, fake_simulate, [utc("2026-11-04T19:00:00Z")], ["A32010"])

    assert [r["horizon_min"] for r in results] == [60, 180]
    one_hour, three_hours = results
    assert one_hour["target_time"] == "2026-11-04T20:00:00Z"
    assert (one_hour["bikes_now"], one_hour["docks_now"]) == (5, 10)
    assert (one_hour["p_bike"], one_hour["p_dock"]) == (0.7, 0.9)
    assert (one_hour["base_p_bike"], one_hour["base_p_dock"]) == (1.0, 1.0)
    assert (one_hour["had_bike"], one_hour["had_dock"]) == (0, 1)
    assert (three_hours["had_bike"], three_hours["had_dock"]) == (1, 1)


def test_run_backtest_skips_start_without_snapshot(conn):
    # 10:00am Boston (15:00Z): no snapshot then, so nothing to test from
    assert run_backtest(conn, fake_simulate, [utc("2026-11-04T15:00:00Z")], ["A32010"]) == []


def test_save_results_replaces_old_ones(conn):
    results = run_backtest(conn, fake_simulate, [utc("2026-11-04T19:00:00Z")], ["A32010"])
    save_results(conn, results, "test")
    save_results(conn, results, "test")  # running again must not duplicate
    count = conn.execute("SELECT COUNT(*) FROM backtest_results").fetchone()[0]
    assert count == 2


def test_stand_in_fades_toward_50_50():
    start = utc("2026-11-04T19:00:00Z")
    p_now, _ = stand_in_simulate("A32010", 5, 10, start, start)
    p_3h, _ = stand_in_simulate("A32010", 5, 10, start, utc("2026-11-04T22:00:00Z"))
    assert p_now == pytest.approx(1.0)
    assert p_3h == pytest.approx(0.75)  # halfway from 100% to 50% after 3 hours
