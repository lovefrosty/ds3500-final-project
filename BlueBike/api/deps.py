"""Shared FastAPI dependencies. Use `conn: sqlite3.Connection = Depends(get_db)` in routes."""
import sqlite3
from typing import Iterator

from bluebike.db import get_connection


def get_db() -> Iterator[sqlite3.Connection]:
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()
