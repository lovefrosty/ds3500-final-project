"""Part 0 tests: trip cleaning and hourly aggregation."""
import pandas as pd
import pytest

from bluebike.trips import clean_trips, hourly_flows


def make_trips(rows):
    return pd.DataFrame(rows, columns=["ride_id", "started_at", "ended_at",
                                       "start_station_id", "end_station_id"])


def test_clean_drops_bad_rows():
    df = make_trips([
        ["r1", "2025-11-03 08:05:00", "2025-11-03 08:20:00", "A1", "B1"],  # good
        ["r1", "2025-11-03 08:05:00", "2025-11-03 08:20:00", "A1", "B1"],  # duplicate
        ["r2", "2025-11-03 09:00:00", "2025-11-03 08:00:00", "A1", "B1"],  # ends before start
        ["r3", "2025-11-03 09:00:00", "2025-11-05 09:00:00", "A1", "B1"],  # 48h trip
        ["r4", "not a date",          "2025-11-03 08:20:00", "A1", "B1"],  # bad time
    ])
    out = clean_trips(df)
    assert len(out) == 1
    assert out.loc[0, "start_station_id"] == "A1"


def test_clean_rejects_wrong_format():
    with pytest.raises(ValueError, match="missing columns"):
        clean_trips(pd.DataFrame({"foo": [1]}))


def test_hourly_flows_counts_and_zero_fill():
    df = clean_trips(make_trips([
        ["r1", "2025-11-03 08:05:00", "2025-11-03 08:20:00", "A1", "B1"],
        ["r2", "2025-11-03 08:40:00", "2025-11-03 09:10:00", "A1", "B1"],
        ["r3", "2025-11-03 09:15:00", "2025-11-03 09:30:00", "B1", "A1"],
    ]))
    flows = hourly_flows(df, month="202511").set_index(["station_id", "date", "hour"])

    assert flows.loc[("A1", "2025-11-03", 8), "departures"] == 2
    assert flows.loc[("B1", "2025-11-03", 8), "arrivals"] == 1
    assert flows.loc[("B1", "2025-11-03", 9), "arrivals"] == 1
    assert flows.loc[("A1", "2025-11-03", 9), "arrivals"] == 1
    # Zero-filled: every hour of November for both stations
    assert len(flows) == 2 * 30 * 24
    assert flows.loc[("A1", "2025-11-20", 3), "departures"] == 0
    # Monday = 0
    assert flows.loc[("A1", "2025-11-03", 8), "day_of_week"] == 0
