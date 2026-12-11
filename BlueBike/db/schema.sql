-- Bluebikes availability project: shared SQLite schema.
-- Every station_id in this database is the Bluebikes station CODE used in the
-- trip files (e.g. "A32010"), NOT the long GBFS id. stations.gbfs_id maps
-- between the two for live-feed lookups.

-- One row per station (from the GBFS station_information feed).
CREATE TABLE IF NOT EXISTS stations (
    station_id   TEXT PRIMARY KEY,   -- trip-file code, e.g. "A32010"
    gbfs_id      TEXT UNIQUE,        -- id used by the live GBFS feeds
    name         TEXT NOT NULL,
    lat          REAL NOT NULL,
    lon          REAL NOT NULL,
    capacity     INTEGER             -- total docks
);

-- Departures and arrivals per station per hour, built from trip history.
-- Hours with no trips are stored as 0 (not missing) for any station that had
-- at least one trip in that month, so models can train on zeros directly.
CREATE TABLE IF NOT EXISTS hourly_flows (
    station_id   TEXT NOT NULL,
    date         TEXT NOT NULL,      -- 'YYYY-MM-DD', Boston local time
    hour         INTEGER NOT NULL,   -- 0-23, Boston local time
    day_of_week  INTEGER NOT NULL,   -- 0 = Monday ... 6 = Sunday
    month        INTEGER NOT NULL,   -- 1-12
    departures   INTEGER NOT NULL DEFAULT 0,
    arrivals     INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (station_id, date, hour)
);
CREATE INDEX IF NOT EXISTS idx_flows_station_dow_hour
    ON hourly_flows (station_id, day_of_week, hour);

-- Part 2: the demand model. For each station, day of week and hour, the average
-- number of bikes that left and arrived in that hour, from hourly_flows (trips
-- before 2026-10-07 only). Built by scripts/train_model.py; read by
-- bluebike/model.py predict_rates().
CREATE TABLE IF NOT EXISTS rate_model (
    station_id   TEXT NOT NULL,
    day_of_week  INTEGER NOT NULL,   -- 0 = Monday ... 6 = Sunday
    hour         INTEGER NOT NULL,   -- 0-23, Boston local time
    departures   REAL NOT NULL,      -- average bikes leaving per hour
    arrivals     REAL NOT NULL,      -- average bikes arriving per hour
    PRIMARY KEY (station_id, day_of_week, hour)
);

-- Past station counts (~every 10 min, Oct 7 - Dec 3 2026), imported from the
-- BU team's log by scripts/import_bu_logs.py. Fixed dataset; not updated live.
CREATE TABLE IF NOT EXISTS status_snapshots (
    station_id     TEXT NOT NULL,
    ts             TEXT NOT NULL,    -- when we fetched it, UTC ISO 'YYYY-MM-DDTHH:MM:SSZ'
    bikes          INTEGER NOT NULL, -- bikes available to rent (incl. e-bikes)
    ebikes         INTEGER,          -- e-bikes among them, if reported
    docks          INTEGER NOT NULL, -- empty docks available to return a bike
    is_renting     INTEGER,          -- 1/0
    is_returning   INTEGER,          -- 1/0
    last_reported  INTEGER,          -- station's own report time (unix seconds)
    PRIMARY KEY (station_id, ts)
);
CREATE INDEX IF NOT EXISTS idx_snapshots_ts ON status_snapshots (ts);

-- Every availability prediction the app makes (written by Part 3). A log only: no part reads it; Part 4 uses backtest_results instead.
CREATE TABLE IF NOT EXISTS predictions (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at   TEXT NOT NULL,      -- UTC ISO
    station_id   TEXT NOT NULL,
    target_time  TEXT NOT NULL,      -- UTC ISO, when the user plans to arrive
    bikes_now    INTEGER,            -- live count used (NULL if historical fallback)
    docks_now    INTEGER,
    p_bike       REAL NOT NULL,      -- probability >= 1 bike at target_time
    p_dock       REAL NOT NULL,      -- probability >= 1 empty dock at target_time
    method       TEXT                -- 'live+model' or 'historical'
);
CREATE INDEX IF NOT EXISTS idx_predictions_station ON predictions (station_id, target_time);

-- Part 4: one row per backtest test (a pretend "now" -> a time later that same
-- Boston day), filled by scripts/run_backtest.py. Unlike `predictions`, it also
-- stores what really happened and the baseline guess, so accuracy is one query.
CREATE TABLE IF NOT EXISTS backtest_results (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    station_id   TEXT NOT NULL,
    start_time   TEXT NOT NULL,      -- UTC ISO, the pretend "now"
    target_time  TEXT NOT NULL,      -- UTC ISO, later the same Boston day
    horizon_min  INTEGER NOT NULL,   -- 30, 60, 180, 360 or 720
    bikes_now    INTEGER NOT NULL,   -- snapshot count at start_time
    docks_now    INTEGER NOT NULL,
    p_bike       REAL NOT NULL,      -- our model's chance of >= 1 bike
    p_dock       REAL NOT NULL,      -- our model's chance of >= 1 empty dock
    base_p_bike  REAL NOT NULL,      -- baseline guess ("what you see now")
    base_p_dock  REAL NOT NULL,
    had_bike     INTEGER NOT NULL,   -- what really happened: 1 = yes, 0 = no
    had_dock     INTEGER NOT NULL,
    method       TEXT NOT NULL       -- which simulation: 'simulate' or 'stand-in'
);
CREATE INDEX IF NOT EXISTS idx_backtest_horizon ON backtest_results (horizon_min, station_id);