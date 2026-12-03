"""Project paths and settings.

Every file that needs a path or a setting imports it from here, so a path
is only written down once.
"""
import os
from pathlib import Path

import yaml

# The PersonalInflation/ folder (this file is PersonalInflation/inflation/config.py)
PROJECT_ROOT = Path(__file__).resolve().parent.parent

CONFIG_PATH = PROJECT_ROOT / "config" / "config.yaml"
SCHEMA_PATH = PROJECT_ROOT / "db" / "schema.sql"
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "inflation.db"


def get_db_path():
    """Where the SQLite database lives.

    Normally data/inflation.db. Tests set the INFLATION_DB environment
    variable to a temporary file, so they never touch the real database.
    """
    return Path(os.environ.get("INFLATION_DB", DEFAULT_DB_PATH))


def load_config():
    """Read config/config.yaml and return it as a Python dictionary."""
    with open(CONFIG_PATH, encoding="utf-8") as file:
        return yaml.safe_load(file)
