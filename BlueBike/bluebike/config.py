"""Paths and URLs shared by every part of the project.

Set the BLUEBIKE_DB environment variable to point everything at a different
database, e.g. `BLUEBIKE_DB=data/sample.db uvicorn api.main:app`.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
MODELS_DIR = ROOT / "models"
SCHEMA_PATH = ROOT / "db" / "schema.sql"

DB_PATH = Path(os.environ.get("BLUEBIKE_DB", DATA_DIR / "bluebikes.db"))
SAMPLE_DB_PATH = DATA_DIR / "sample.db"

TIMEZONE = "America/New_York"

# Live feeds (listed at https://gbfs.bluebikes.com/gbfs/gbfs.json)
GBFS_STATION_INFO_URL = "https://gbfs.lyft.com/gbfs/1.1/bos/en/station_information.json"
GBFS_STATION_STATUS_URL = "https://gbfs.lyft.com/gbfs/1.1/bos/en/station_status.json"

# Monthly trip history, e.g. .../202510-bluebikes-tripdata.zip
TRIP_URL_TEMPLATE = "https://s3.amazonaws.com/hubway-data/{ym}-bluebikes-tripdata.zip"
