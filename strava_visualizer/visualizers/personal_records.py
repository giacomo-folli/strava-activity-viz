"""Personal records visualizer."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING, Any

from ..database.queries import get_personal_records
from ..utils.colors import Colors
from ..utils.formatters import format_date, format_distance, format_duration, format_elevation

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig


def _format_record_line(value_str: str, row: dict[str, Any], date_format: str) -> str:
    """Format a personal record detail line safely handling NULL columns."""
    name = row["name"] or "Unnamed Activity"
    activity_type = row["type"] or "Unknown"
    date = format_date(row["start_date"], date_format)
    return f"  {value_str} - {name} ({activity_type}) on {date}"


def show_personal_records(conn: sqlite3.Connection, config: StravaConfig | None = None) -> None:
    """Render personal records (longest distance, longest moving time, highest elevation gain)."""
    date_format = config.get_date_format() if config else "%Y-%m-%d"
    records = get_personal_records(conn, config)

    print(f"{Colors.HEADER}{Colors.BOLD}=== PERSONAL RECORDS ==={Colors.ENDC}")

    sections = (
        ("longest_distance", "Longest Distance", "distance", format_distance),
        ("longest_time", "Longest Time", "moving_time", format_duration),
        ("highest_elevation", "Highest Elevation Gain", "total_elevation_gain", format_elevation),
    )

    found_any = False
    for key, title, field, formatter in sections:
        row = records.get(key)
        if row:
            found_any = True
            print(f"{Colors.OKGREEN}{title}:{Colors.ENDC}")
            print(_format_record_line(formatter(row[field]), row, date_format))
            print()

    if not found_any:
        print(f"{Colors.WARNING}No personal records found.{Colors.ENDC}")
        print()
