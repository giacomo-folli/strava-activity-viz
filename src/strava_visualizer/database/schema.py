"""SQLite database path defaults and strava-offline compatible schema creation."""

from __future__ import annotations

import os
from pathlib import Path
import sqlite3

DEFAULT_DATA_DIR_NAME = "strava-visualizer"
DEFAULT_DB_FILENAME = "strava.db"

# Schema matches `strava-offline` so databases are 100% interchangeable.
_CREATE_BIKE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS bike (
    id TEXT PRIMARY KEY,
    name TEXT,
    json TEXT
)
"""

_CREATE_ACTIVITY_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS activity (
    id INTEGER PRIMARY KEY,
    upload_id TEXT,
    name TEXT,
    start_date TEXT,
    moving_time INTEGER,
    elapsed_time INTEGER,
    distance REAL,
    total_elevation_gain REAL,
    gear_id TEXT,
    type TEXT,
    sport_type TEXT,
    commute BOOLEAN,
    trainer BOOLEAN,
    has_location_data BOOLEAN,
    json TEXT
)
"""


def resolve_default_db_file() -> str:
    """Resolve the default SQLite DB path using XDG_DATA_HOME / LOCALAPPDATA."""
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    else:
        xdg_data = os.environ.get("XDG_DATA_HOME", "").strip()
        base = Path(xdg_data).expanduser() if xdg_data else Path.home() / ".local" / "share"

    return str(base / DEFAULT_DATA_DIR_NAME / DEFAULT_DB_FILENAME)


def ensure_database_schema(db_path: str | Path) -> sqlite3.Connection:
    """Open the SQLite database read-write and ensure the bike and activity tables exist."""
    resolved = Path(db_path).expanduser().resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(resolved))
    conn.row_factory = sqlite3.Row
    conn.execute(_CREATE_BIKE_TABLE_SQL)
    conn.execute(_CREATE_ACTIVITY_TABLE_SQL)
    conn.commit()
    return conn
