"""Download monthly trip files and build the `hourly_flows` table.

Usage:
    python scripts/build_flows.py                        # default: the past ~14 months
    python scripts/build_flows.py 202510 202511 202512   # specific months

Trip files are cached in data/raw/, so reruns skip the download. Months that aren't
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

from bluebike.config import RAW_DIR, TRIP_BASE_URL, TRIP_FILE_NAMES
from bluebike.config import BUILD_DB_PATH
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
    """Fetch one month's trip file into data/raw/ (or reuse the cached copy).

    Tries each name in TRIP_FILE_NAMES, since Bluebikes names some months
    differently. Returns None if no name exists (month not published yet).
    """
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    names = [n.format(ym=ym) for n in TRIP_FILE_NAMES]
    for name in names:
        cached = RAW_DIR / name
        if cached.exists() and cached.stat().st_size > 0:
            return cached

    for name in names:
        dest = RAW_DIR / name
        try:
            req = urllib.request.Request(TRIP_BASE_URL + name,
                                         headers={"User-Agent": "bluebike-class-project"})
            with urllib.request.urlopen(req, timeout=120, context=_ssl_context()) as resp:
                dest.write_bytes(resp.read())
        except urllib.error.HTTPError as exc:
            if exc.code in (403, 404):  # S3 answers 403 for a missing key: try the next name
                continue
            print(f"  {ym}: download failed ({exc.code}), skipping")
            return None
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            hint = " (try: pip install certifi)" if "CERTIFICATE" in str(exc) else ""
            print(f"  {ym}: download failed{hint}, skipping: {exc}")
            dest.unlink(missing_ok=True)
            return None
        print(f"  {ym}: downloaded {name} ({dest.stat().st_size / 1e6:.0f} MB)")
        return dest

    print(f"  {ym}: not published yet, skipping")
    return None


def read_trip_file(path) -> pd.DataFrame:
    """Read a month of trips from a .zip / .csv.zip, or from a plain .csv."""
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, dtype=str, low_memory=False)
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

    conn = get_connection(BUILD_DB_PATH)  # the full database, never the sample
    built = 0
    for ym in months:
        path = download(ym)
        if path is None:
            continue
        raw = read_trip_file(path)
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
