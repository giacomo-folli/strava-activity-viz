"""Database connection utilities."""

from __future__ import annotations

from pathlib import Path
import sqlite3
import sys

from ..utils.colors import Colors


def connect_to_db(db_path: str | Path) -> sqlite3.Connection:
    """Connect to the SQLite database in read-only mode and validate schema."""
    conn: sqlite3.Connection | None = None
    try:
        resolved = Path(db_path).expanduser().resolve()
        uri = f"{resolved.as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        conn.row_factory = sqlite3.Row

        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='activity'"
        )
        if cursor.fetchone() is None:
            conn.close()
            print(
                f"{Colors.FAIL}Error: Database '{db_path}' does not contain the required 'activity' table.{Colors.ENDC}",
                file=sys.stderr,
            )
            sys.exit(1)

        return conn
    except sqlite3.Error as e:
        if conn is not None:
            conn.close()
        print(f"{Colors.FAIL}Error connecting to database: {e}{Colors.ENDC}", file=sys.stderr)
        sys.exit(1)
