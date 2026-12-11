"""Paths and URLs shared by every part of the project.

Which database is used (DB_PATH):
  1. BLUEBIKE_DB, if set, e.g. `BLUEBIKE_DB=data/sample.db uvicorn api.main:app`
  2. otherwise data/bluebikes.db, the full data, if you have built it
  3. otherwise data/sample.db, the small copy in the repo, so a fresh clone works

The scripts that build the full database write to BUILD_DB_PATH instead, which
never falls back to the sample.
"""
import os
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
SCHEMA_PATH = ROOT / "db" / "schema.sql"

FULL_DB_PATH = DATA_DIR / "bluebikes.db"
SAMPLE_DB_PATH = DATA_DIR / "sample.db"


def _has_stations(path: Path) -> bool:
    """True if the database file exists and has at least one station in it."""
    if not path.exists():
        return False
    try:
        with closing(sqlite3.connect(f"file:{path}?mode=ro", uri=True)) as conn:
            return conn.execute("SELECT 1 FROM stations LIMIT 1").fetchone() is not None
    except sqlite3.Error:
        return False


if os.environ.get("BLUEBIKE_DB"):
    DB_PATH = Path(os.environ["BLUEBIKE_DB"])
    BUILD_DB_PATH = DB_PATH
else:
    DB_PATH = FULL_DB_PATH if _has_stations(FULL_DB_PATH) else SAMPLE_DB_PATH
    BUILD_DB_PATH = FULL_DB_PATH

TIMEZONE = "America/New_York"

# Live feeds (listed at https://gbfs.bluebikes.com/gbfs/gbfs.json)
GBFS_STATION_INFO_URL = "https://gbfs.lyft.com/gbfs/1.1/bos/en/station_information.json"
GBFS_STATION_STATUS_URL = "https://gbfs.lyft.com/gbfs/1.1/bos/en/station_status.json"

# Monthly trip history. Bluebikes isn't consistent about file names: most months
# are {ym}-bluebikes-tripdata.zip, but some are .csv.zip (202511) or a plain,
# unzipped .csv (202609). build_flows.py tries each name in this order.
TRIP_BASE_URL = "https://s3.amazonaws.com/hubway-data/"
TRIP_FILE_NAMES = [
    "{ym}-bluebikes-tripdata.zip",
    "{ym}-bluebikes-tripdata.csv.zip",
    "{ym}-bluebikes-tripdata.csv",
]
