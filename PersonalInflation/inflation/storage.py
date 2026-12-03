"""Reading and writing the database (adapted from MP3's MovieStorage).

PriceStorage is finished (Part 0) and shared by everyone.
ProfileStorage is a TODO for Part 2.

Each class takes an open connection, so API routes can pass in the one
they get from Depends(get_db).
"""
import json  # noqa: F401  (Part 2 will use this)
from datetime import datetime, timezone  # noqa: F401  (Part 2 will use this)

import pandas as pd


class PriceStorage:
    """Series information and monthly prices."""

    def __init__(self, conn):
        self.conn = conn

    # ------------------------------------------------------------------
    # Writing (used by scripts/load_data.py and the tests)
    # ------------------------------------------------------------------
    def save_series(self, series_key, fred_id, name, kind, region):
        """Add a series, or update it if it already exists."""
        with self.conn:  # one transaction: saved together or not at all
            self.conn.execute(
                """
                INSERT INTO series (series_key, fred_id, name, kind, region)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(series_key) DO UPDATE SET
                    fred_id = excluded.fred_id,
                    name = excluded.name,
                    kind = excluded.kind,
                    region = excluded.region
                """,
                (series_key, fred_id, name, kind, region),
            )

    def save_prices(self, series_key, df):
        """Replace all prices for one series with the rows in df.

        df needs a 'date' column (datetime) and a 'value' column (number).
        Deleting first means loading the same file twice gives the same result.
        """
        rows = []
        for date, value in zip(df["date"], df["value"]):
            rows.append((series_key, date.strftime("%Y-%m-%d"), float(value)))

        with self.conn:  # if anything fails, nothing is deleted or added
            self.conn.execute("DELETE FROM prices WHERE series_key = ?", (series_key,))
            self.conn.executemany(
                "INSERT INTO prices (series_key, date, value) VALUES (?, ?, ?)",
                rows,
            )
        return len(rows)

    # ------------------------------------------------------------------
    # Reading (used by every feature)
    # ------------------------------------------------------------------
    def list_series(self):
        """Every series with its date range, e.g. for dropdown menus.

        LEFT JOIN keeps a series even if it has no prices yet.
        """
        rows = self.conn.execute(
            """
            SELECT s.series_key, s.fred_id, s.name, s.kind, s.region,
                   MIN(p.date) AS first_date,
                   MAX(p.date) AS last_date,
                   COUNT(p.date) AS points
            FROM series AS s
            LEFT JOIN prices AS p ON p.series_key = s.series_key
            GROUP BY s.series_key
            ORDER BY s.kind, s.name
            """
        ).fetchall()

        result = []
        for row in rows:
            item = dict(row)
            # Call it "key" in the API, and put it first so it's easy to read
            item = {"key": item.pop("series_key"), **item}
            result.append(item)
        return result

    def get_series(self, series_key):
        """Information about one series, or None if the key is unknown."""
        row = self.conn.execute(
            "SELECT series_key, fred_id, name, kind, region FROM series WHERE series_key = ?",
            (series_key,),
        ).fetchone()
        if row is None:
            return None
        item = dict(row)
        return {"key": item.pop("series_key"), **item}

    def get_prices(self, series_key, start_year=None, end_year=None):
        """Monthly prices for one series as a DataFrame with 'date' and 'value'.

        start_year and end_year are optional. The 'date' column comes back as
        real datetimes, ready for inflation/analysis.py.
        """
        start = f"{start_year}-01-01" if start_year is not None else "0000-01-01"
        end = f"{end_year}-12-31" if end_year is not None else "9999-12-31"

        rows = self.conn.execute(
            """
            SELECT date, value FROM prices
            WHERE series_key = ? AND date >= ? AND date <= ?
            ORDER BY date
            """,
            (series_key, start, end),
        ).fetchall()

        df = pd.DataFrame([dict(row) for row in rows], columns=["date", "value"])
        df["date"] = pd.to_datetime(df["date"])
        return df


class ProfileStorage:
    """Saved spending profiles. TODO (Part 2): fill in the three methods.

    A spending profile is a name plus a dictionary of monthly amounts,
    e.g. {"rent": 1200, "groceries": 300}. SQLite can't store a dictionary,
    so save it as JSON text with json.dumps() and read it back with
    json.loads(), the same trick MP3's cache used.
    """

    def __init__(self, conn):
        self.conn = conn

    def save(self, name, spending):
        """Insert a profile and return its new profile_id.

        TODO (Part 2):
        - created_at = datetime.now(timezone.utc).isoformat()
        - INSERT INTO profiles (name, spending_json, created_at) VALUES (?, ?, ?)
          inside `with self.conn:`
        - The name column is UNIQUE, so a repeated name raises
          sqlite3.IntegrityError. Let the API turn that into a 409 error.
        - Return the cursor's lastrowid.
        """
        raise NotImplementedError("Part 2: save a profile")

    def list_all(self):
        """Return [{"profile_id", "name", "spending", "created_at"}, ...], newest first.

        TODO (Part 2): SELECT ... ORDER BY created_at DESC, and json.loads()
        each spending_json back into a dictionary.
        """
        raise NotImplementedError("Part 2: list profiles")

    def get(self, name):
        """Return one profile as a dictionary, or None if the name is unknown.

        TODO (Part 2)
        """
        raise NotImplementedError("Part 2: get one profile")
