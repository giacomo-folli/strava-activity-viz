"""Personal records visualizer."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING, Any, Callable

from ..database.queries import get_personal_records
from ..utils.colors import Colors
from ..utils.formatters import (
    DEFAULT_DATE_FORMAT,
    format_date,
    format_distance,
    format_duration,
    format_elevation,
)
from ._rendering import print_empty_notice, print_section_header

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig

# Declarative table of (query_result_key, display_title, row_field, value_formatter).
_RECORD_SECTIONS: tuple[tuple[str, str, str, Callable[[Any], str]], ...] = (
    ("longest_distance", "Longest Distance", "distance", format_distance),
    ("longest_time", "Longest Time", "moving_time", format_duration),
    ("highest_elevation", "Highest Elevation Gain", "total_elevation_gain", format_elevation),
)


def _format_record_line(value_str: str, row: dict[str, Any], date_format: str) -> str:
    """Format a single personal record line, substituting defaults for NULL columns."""
    name = row["name"] or "Unnamed Activity"
    activity_type = row["type"] or "Unknown"
    date = format_date(row["start_date"], date_format)
    return f"  {value_str} - {name} ({activity_type}) on {date}"


def show_personal_records(conn: sqlite3.Connection, config: StravaConfig | None = None) -> None:
    """Render personal records for longest distance, longest moving time, and highest elevation."""
    date_format = config.get_date_format() if config else DEFAULT_DATE_FORMAT
    records = get_personal_records(conn, config)

    print_section_header("PERSONAL RECORDS")

    found_any = False
    for key, title, field, formatter in _RECORD_SECTIONS:
        row = records.get(key)
        if row:
            found_any = True
            print(f"{Colors.OKGREEN}{title}:{Colors.ENDC}")
            print(_format_record_line(formatter(row[field]), row, date_format))
            print()

    if not found_any:
        print_empty_notice("No personal records found.")
