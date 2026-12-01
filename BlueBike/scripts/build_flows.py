"""Download monthly trip files and build the `hourly_flows` table.

Usage:
    python scripts/build_flows.py                        # default: the past ~14 months
    python scripts/build_flows.py 202510 202511 202512   # specific months

Zips are cached in data/raw/, so reruns skip the download. Months that aren't
published yet are skipped with a message. Each month replaces its own rows,
so it's safe to rerun.
"""
import _path  # noqa: F401

import argparse
import urllib.error
import urllib.request
import zipfile
from datetime import date

import pandas as pd

from bluebike.config import RAW_DIR, TRIP_URL_TEMPLATE
from bluebike.db import get_connection
from bluebike.gbfs import _ssl_context
from bluebike.trips import clean_trips, hourly_flows


def default_months(n: int = 14) -> list[str]:
    """The n months before the current one (newest few may not be published yet)."""
    today = date.today()
    y, m = today.year, today.month
    out = []
    for _ in range(n):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        out.append(f"{y}{m:02d}")
    return sorted(out)


def download(ym: str) -> "Path | None":
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    dest = RAW_DIR / f"{ym}-bluebikes-tripdata.zip"
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    url = TRIP_URL_TEMPLATE.format(ym=ym)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "bluebike-class-project"})
        with urllib.request.urlopen(req, timeout=120, context=_ssl_context()) as resp:
            dest.write_bytes(resp.read())
    except urllib.error.HTTPError as exc:
        print(f"  {ym}: not available ({exc.code}), skipping")
        return None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        hint = " (try: pip install certifi)" if "CERTIFICATE" in str(exc) else ""
        print(f"  {ym}: download failed{hint}, skipping: {exc}")
        dest.unlink(missing_ok=True)
        return None
    print(f"  {ym}: downloaded {dest.stat().st_size / 1e6:.0f} MB")
    return dest


def read_trip_zip(path) -> pd.DataFrame:
    with zipfile.ZipFile(path) as zf:
        csvs = [n for n in zf.namelist()
                if n.lower().endswith(".csv") and not n.startswith("__MACOSX")]
        if not csvs:
            raise ValueError(f"No CSV inside {path}")
        with zf.open(csvs[0]) as f:
            return pd.read_csv(f, dtype=str, low_memory=False)


def save_month(conn, ym: str, flows: pd.DataFrame) -> None:
    start = f"{ym[:4]}-{ym[4:]}-01"
    end = (pd.Timestamp(start) + pd.offsets.MonthBegin(1)).strftime("%Y-%m-%d")
    conn.execute("DELETE FROM hourly_flows WHERE date >= ? AND date < ?", (start, end))
    flows.to_sql("hourly_flows", conn, if_exists="append", index=False, chunksize=50_000)
    conn.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description="Build hourly_flows from trip files")
    parser.add_argument("months", nargs="*", help="YYYYMM months (default: recent 12)")
    args = parser.parse_args()
    months = args.months or default_months()

    conn = get_connection()
    built = 0
    for ym in months:
        path = download(ym)
        if path is None:
            continue
        raw = read_trip_zip(path)
        trips = clean_trips(raw)
        flows = hourly_flows(trips, month=ym)
        save_month(conn, ym, flows)
        built += 1
        print(f"  {ym}: {len(raw):,} trips -> {len(trips):,} clean -> "
              f"{len(flows):,} station-hours, {flows['station_id'].nunique()} stations")

    # How many trip-file station codes match the live station list?
    codes = {r[0] for r in conn.execute("SELECT DISTINCT station_id FROM hourly_flows")}
    known = {r[0] for r in conn.execute("SELECT station_id FROM stations")}
    if known and codes:
        print(f"\nStation match: {len(codes & known)}/{len(codes)} trip-file stations "
              f"found in the live station list.")
    print(f"Done: {built} month(s) built.")


if __name__ == "__main__":
    main()
