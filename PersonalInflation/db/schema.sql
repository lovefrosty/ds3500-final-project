-- Database schema for the Personal Inflation app (SQLite).
-- "IF NOT EXISTS" means running this file twice is safe: it only creates
-- tables that are missing. inflation/db.py runs it on every connection.

-- One row per price series (rent, groceries, all items in Boston, ...).
CREATE TABLE IF NOT EXISTS series (
    series_key TEXT PRIMARY KEY,   -- our short name, e.g. 'rent'
    fred_id    TEXT NOT NULL,      -- FRED series ID, e.g. 'CUUR0000SEHA'
    name       TEXT NOT NULL,      -- name shown to users, e.g. 'Rent'
    kind       TEXT NOT NULL,      -- 'all_items' or 'category'
    region     TEXT NOT NULL       -- 'US' or 'Boston'
);

-- One row per series per month. Filled by scripts/load_data.py.
CREATE TABLE IF NOT EXISTS prices (
    series_key TEXT NOT NULL REFERENCES series(series_key),
    date       TEXT NOT NULL,      -- first day of the month, 'YYYY-MM-DD'
    value      REAL NOT NULL,      -- price index level (1982-84 = 100)
    PRIMARY KEY (series_key, date)
);

-- Spending profiles that users save (Part 2 fills and reads this table).
CREATE TABLE IF NOT EXISTS profiles (
    profile_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL UNIQUE,  -- e.g. 'Khanh student budget'
    spending_json TEXT NOT NULL,         -- JSON text: {"rent": 1200, "groceries": 300}
    created_at    TEXT NOT NULL          -- UTC time, ISO format
);
