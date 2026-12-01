"""SQLite helpers. Everyone should open the database through get_connection()."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from bluebike.config import DB_PATH, SCHEMA_PATH


def get_connection(db_path: Path | str | None = None) -> sqlite3.Connection:
    """Open the project database (creating tables if needed). Rows behave like dicts."""
    path = Path(db_path) if db_path else DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")  # lets the collector write while the API reads
    init_db(conn)
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create all tables from db/schema.sql. Safe to run repeatedly."""
    conn.executescript(SCHEMA_PATH.read_text())
    conn.commit()


def table_counts(conn: sqlite3.Connection) -> dict[str, int]:
    """Row count per table, handy for sanity checks."""
    tables = ["stations", "hourly_flows", "status_snapshots", "predictions"]
    return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in tables}
