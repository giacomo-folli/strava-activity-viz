"""Database connection utilities."""

import sqlite3
import sys
from ..utils.colors import Colors


def connect_to_db(db_path):
    """Connect to the SQLite database."""
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        return conn
    except sqlite3.Error as e:
        print(f"{Colors.FAIL}Error connecting to database: {e}{Colors.ENDC}")
        sys.exit(1)