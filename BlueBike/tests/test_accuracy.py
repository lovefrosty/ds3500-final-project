"""Part 4 tests: Accuracy check."""
from datetime import date, timezone

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from bluebike.accuracy import (
    accuracy_report, accuracy_summary, baseline_guess, busy_station_ids, calibration,
    choose_start_times,
    parse_utc, run_backtest, same_boston_day, save_results, score, snapshot_near,
    stand_in_simulate, to_utc_text,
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


def test_run_backtest_counts_from_the_snapshot_actually_used(conn):
    # Planned start 2:08pm (19:08Z): the closest snapshot is 2:10pm (19:10Z, 4 bikes).
    # "1 hour ahead" must mean 1 hour after 2:10pm, not after 2:08pm.
    results = run_backtest(conn, fake_simulate, [utc("2026-11-04T19:08:00Z")], ["A32010"])
    one_hour = results[0]
    assert one_hour["horizon_min"] == 60
    assert one_hour["start_time"] == "2026-11-04T19:10:00Z"
    assert one_hour["target_time"] == "2026-11-04T20:10:00Z"
    assert one_hour["bikes_now"] == 4

def test_run_backtest_skips_start_without_snapshot(conn):
    # 10:00am Boston (15:00Z): no snapshot then, so nothing to test from
    assert run_backtest(conn, fake_simulate, [utc("2026-11-04T15:00:00Z")], ["A32010"]) == []


def test_run_backtest_skips_out_of_service_station(conn):
    # 0 bikes and 0 docks means the station is closed: the app says "offline", so no test
    conn.executemany(
        "INSERT INTO status_snapshots (station_id, ts, bikes, docks) VALUES (?, ?, ?, ?)",
        [("B32002", "2026-11-04T19:00:00Z", 0, 0), ("B32002", "2026-11-04T20:00:00Z", 3, 12)],
    )
    conn.commit()
    assert run_backtest(conn, fake_simulate, [utc("2026-11-04T19:00:00Z")], ["B32002"]) == []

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


# --- Summary math ---

def test_score_examples():
    # Said 80% and it happened: (0.8 - 1)^2 = 0.04. Didn't happen: (0.8 - 0)^2 = 0.64
    assert score(pd.Series([0.8]), pd.Series([1])) == pytest.approx(0.04)
    assert score(pd.Series([0.8]), pd.Series([0])) == pytest.approx(0.64)
    # Baseline (0% or 100%) wrong 1 time out of 4 -> score 0.25
    assert score(pd.Series([1.0, 1.0, 1.0, 0.0]), pd.Series([1, 1, 0, 0])) == pytest.approx(0.25)


def test_calibration_buckets():
    # Two predictions in 70-80% (one happened), one at exactly 100% (happened)
    rows = calibration(pd.Series([0.72, 0.78, 1.0]), pd.Series([1, 0, 1]))
    assert rows == [
        {"bucket": "70-80%", "predicted": 0.75, "actual": 0.5, "tests": 2},
        {"bucket": "90-100%", "predicted": 1.0, "actual": 1.0, "tests": 1},
    ]


def test_accuracy_report_and_summary(conn):
    # Using the fake simulation (always 70% bike) on the 2 tests from earlier:
    #   1 h: no bike  -> model (0.7-0)^2 = 0.49, baseline said 100% -> wrong (1.0)
    #   3 h: bike     -> model (0.7-1)^2 = 0.09, baseline right (0.0)
    results = run_backtest(conn, fake_simulate, [utc("2026-11-04T19:00:00Z")], ["A32010"])
    save_results(conn, results, "test")

    report = accuracy_report(conn, kind="bike")
    assert report["tests"] == 2
    assert report["actual_rate"] == 0.5
    assert report["model_score"] == pytest.approx(0.29)     # (0.49 + 0.09) / 2
    assert report["baseline_score"] == pytest.approx(0.5)   # wrong 1 of 2
    assert report["model_beats_baseline"] is True

    only_1h = accuracy_report(conn, kind="bike", horizon_min=60)
    assert only_1h["tests"] == 1

    summary = accuracy_summary(conn, kind="bike")
    assert [row["horizon_min"] for row in summary["by_horizon"]] == [60, 180]
    # The test database has no trip counts, so no station counts as busy
    assert [row["group"] for row in summary["busy_vs_quiet"]] == ["quiet"]


def test_busy_stations_are_worked_out_per_database(tmp_path):
    """The busy list is kept in memory, but each database file gets its own."""
    def database_where_busiest_is(name, station_id):
        conn = get_connection(tmp_path / name)
        conn.executemany(
            "INSERT INTO hourly_flows (station_id, date, hour, day_of_week, month,"
            " departures, arrivals) VALUES (?, '2026-09-01', 8, 1, 9, ?, ?)",
            [("A1", 1, 1), ("B2", 1, 1), (station_id, 20, 20)],
        )
        conn.commit()
        return conn

    first = database_where_busiest_is("first.db", "C3")
    second = database_where_busiest_is("second.db", "D4")
    assert busy_station_ids(first) == {"C3"}
    assert busy_station_ids(second) == {"D4"}
    assert busy_station_ids(first) == {"C3"}   # the second database didn't replace it
    first.close()
    second.close()


def test_no_results_returns_none(conn):
    assert accuracy_report(conn) is None
    assert accuracy_summary(conn) is None


# --- The endpoints: GET /accuracy and GET /accuracy/summary ---

@pytest.fixture
def client(conn, tmp_path, monkeypatch):
    """API client using the same temporary database, with one station and the 2 backtest results above."""
    conn.execute(
        "INSERT INTO stations (station_id, gbfs_id, name, lat, lon, capacity) "
        "VALUES ('A32010', 'uuid-1', 'Mass Ave', 42.35, -71.09, 15)"
    )
    conn.commit()
    results = run_backtest(conn, fake_simulate, [utc("2026-11-04T19:00:00Z")], ["A32010"])
    save_results(conn, results, "test")

    import api.deps
    monkeypatch.setattr(api.deps, "get_connection", lambda: get_connection(tmp_path / "test.db"))
    from api.main import app
    return TestClient(app)


def test_accuracy_endpoint_all_stations(client):
    resp = client.get("/accuracy")
    assert resp.status_code == 200
    body = resp.json()
    assert body["tests"] == 2
    assert body["model_score"] == pytest.approx(0.29)
    assert body["baseline_score"] == pytest.approx(0.5)
    assert body["model_beats_baseline"] is True
    assert len(body["calibration"]) == 1  # both predictions were 70%


def test_accuracy_endpoint_filters(client):
    one_hour = client.get("/accuracy", params={"station_id": "A32010", "horizon_min": 60})
    assert one_hour.status_code == 200
    assert one_hour.json()["tests"] == 1

    # Docks: both times there really was an empty dock; we said 90%
    docks = client.get("/accuracy", params={"kind": "dock"})
    assert docks.json()["actual_rate"] == 1.0
    assert docks.json()["model_score"] == pytest.approx(0.01)  # (0.9 - 1)^2


def test_accuracy_summary_endpoint(client):
    resp = client.get("/accuracy/summary")
    assert resp.status_code == 200
    assert [row["horizon_min"] for row in resp.json()["by_horizon"]] == [60, 180]


def test_accuracy_endpoint_errors(client):
    assert client.get("/accuracy", params={"station_id": "NOPE"}).status_code == 404
    assert client.get("/accuracy", params={"kind": "scooter"}).status_code == 422
    assert client.get("/accuracy", params={"horizon_min": 45}).status_code == 422


def test_accuracy_endpoints_before_backtest_is_run(client, conn):
    conn.execute("DELETE FROM backtest_results")
    conn.commit()
    resp = client.get("/accuracy/summary")
    assert resp.status_code == 404
    assert "run_backtest.py" in resp.json()["detail"]
