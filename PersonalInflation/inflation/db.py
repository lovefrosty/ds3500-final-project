"""Opening the SQLite database (adapted from MP3's database.py).

Always open the database with get_connection(). In API routes, use
Depends(get_db) from api/deps.py, which calls this for you.
"""
import sqlite3

from inflation.config import SCHEMA_PATH, get_db_path


def get_connection():
    """Open the database and make sure all tables exist."""
    db_path = get_db_path()

    # Create the data/ folder if it isn't there yet
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # check_same_thread=False: FastAPI may open the connection in one thread
    # and use it in another. That's safe here because every request gets
    # its own connection.
    conn = sqlite3.connect(db_path, check_same_thread=False)

    # Rows behave like dictionaries: row["name"] instead of row[2]
    conn.row_factory = sqlite3.Row

    # Create any missing tables (safe to run every time)
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    return conn
