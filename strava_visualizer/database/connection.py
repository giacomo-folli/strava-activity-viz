"""Read-only SQLite database connection and upfront schema validation."""

from __future__ import annotations

from pathlib import Path
import sqlite3
import sys

from ..utils.colors import Colors


def connect_to_db(db_path: str | Path) -> sqlite3.Connection:
    """Open the SQLite database read-only and verify the required 'activity' table exists.

    Exits with status 1 and prints a user-facing error to stderr if the file is not
    a readable SQLite database or is missing the expected schema.
    """
    conn: sqlite3.Connection | None = None
    try:
        # Path.as_uri() safely percent-encodes spaces, '#', and '?' before adding ?mode=ro.
        # Opening read-only guarantees this CLI can never accidentally create or mutate a DB.
        resolved = Path(db_path).expanduser().resolve()
        uri = f"{resolved.as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True)
        conn.row_factory = sqlite3.Row

        # SQLite defers file-format validation until the first query, so probing
        # sqlite_master here catches both corrupt/non-SQLite files and wrong schemas early.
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
