"""Recent activities visualizer."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from ..database.queries import get_recent_activities
from ..utils.colors import Colors
from ..utils.formatters import (
    format_date,
    format_distance,
    format_duration,
    format_elevation,
    truncate_text,
)

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig


def show_recent_activities(
    conn: sqlite3.Connection,
    limit: int = 10,
    config: StravaConfig | None = None,
) -> None:
    """Render recent activities in a dynamically aligned table."""
    activities = get_recent_activities(conn, limit, config)

    print(f"{Colors.HEADER}{Colors.BOLD}=== RECENT ACTIVITIES (Last {limit}) ==={Colors.ENDC}")

    if not activities:
        print(f"{Colors.WARNING}No activities found.{Colors.ENDC}")
        print()
        return

    date_format = config.get_date_format() if config else "%Y-%m-%d"
    headers = ("Date", "Type", "Distance", "Time", "Elevation", "Name")

    formatted_rows = [
        (
            format_date(activity["start_date"], date_format),
            activity["type"] or "Unknown",
            format_distance(activity["distance"]),
            format_duration(activity["moving_time"]),
            format_elevation(activity["total_elevation_gain"]),
            truncate_text(activity["name"] or "Unnamed Activity", 30),
        )
        for activity in activities
    ]

    widths = [
        max(len(headers[col]), *(len(row[col]) for row in formatted_rows))
        for col in range(len(headers) - 1)
    ]

    def _format_row(cols: tuple[str, ...]) -> str:
        fixed = "  ".join(f"{cols[i]:<{widths[i]}}" for i in range(len(widths)))
        return f"{fixed}  {cols[-1]}"

    header_line = _format_row(headers)
    max_row_width = max(len(header_line), *(len(_format_row(row)) for row in formatted_rows))

    print(header_line)
    print("-" * max_row_width)
    for row in formatted_rows:
        print(_format_row(row))
    print()
