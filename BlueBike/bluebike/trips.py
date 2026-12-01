"""Turn raw Bluebikes trip files into hourly departures/arrivals per station."""
from __future__ import annotations

import pandas as pd

# Current trip-file format (2023+). Older files used different names
# ("starttime", "start station id", ...); RENAMES maps them where possible.
REQUIRED = ["started_at", "ended_at", "start_station_id", "end_station_id"]
RENAMES = {
    "starttime": "started_at",
    "stoptime": "ended_at",
    "start station id": "start_station_id",
    "end station id": "end_station_id",
}


def clean_trips(df: pd.DataFrame) -> pd.DataFrame:
    """Keep the columns we need, parse times, drop unusable rows.

    Drops: duplicate ride_ids, rows missing a station or time, trips that end
    before they start, and trips longer than 24 hours (lost/broken bikes).
    """
    df = df.rename(columns={k: v for k, v in RENAMES.items() if k in df.columns})
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Trip file is missing columns: {missing}")

    if "ride_id" in df.columns:
        df = df.drop_duplicates(subset="ride_id")
    df = df[REQUIRED].copy()

    for col in ("start_station_id", "end_station_id"):
        df[col] = df[col].astype("string").str.strip()
        df.loc[df[col] == "", col] = pd.NA
    df["started_at"] = pd.to_datetime(df["started_at"], errors="coerce")
    df["ended_at"] = pd.to_datetime(df["ended_at"], errors="coerce")

    df = df.dropna(subset=["started_at", "ended_at"])
    duration = df["ended_at"] - df["started_at"]
    df = df[(duration >= pd.Timedelta(0)) & (duration <= pd.Timedelta(hours=24))]
    return df.reset_index(drop=True)


def hourly_flows(trips: pd.DataFrame, month: str | None = None) -> pd.DataFrame:
    """Count departures and arrivals per station per hour.

    If `month` ('YYYYMM') is given, every station seen that month gets a row
    for every hour of the month (zeros filled), and trips outside the month
    are dropped. Output matches the `hourly_flows` table.
    """
    dep = (trips.dropna(subset=["start_station_id"])
                .assign(slot=lambda d: d["started_at"].dt.floor("h"))
                .groupby(["start_station_id", "slot"]).size()
                .rename("departures"))
    dep.index = dep.index.set_names(["station_id", "slot"])
    arr = (trips.dropna(subset=["end_station_id"])
                .assign(slot=lambda d: d["ended_at"].dt.floor("h"))
                .groupby(["end_station_id", "slot"]).size()
                .rename("arrivals"))
    arr.index = arr.index.set_names(["station_id", "slot"])

    flows = pd.concat([dep, arr], axis=1).fillna(0).astype(int)

    if month is not None:
        start = pd.Timestamp(f"{month[:4]}-{month[4:]}-01")
        end = start + pd.offsets.MonthBegin(1)
        slots = pd.date_range(start, end, freq="h", inclusive="left")
        stations = flows.index.get_level_values("station_id").unique()
        full = pd.MultiIndex.from_product([stations, slots], names=["station_id", "slot"])
        flows = flows.reindex(full, fill_value=0)

    out = flows.reset_index()
    out["date"] = out["slot"].dt.strftime("%Y-%m-%d")
    out["hour"] = out["slot"].dt.hour
    out["day_of_week"] = out["slot"].dt.dayofweek
    out["month"] = out["slot"].dt.month
    out["station_id"] = out["station_id"].astype(str)
    return out[["station_id", "date", "hour", "day_of_week", "month",
                "departures", "arrivals"]]
