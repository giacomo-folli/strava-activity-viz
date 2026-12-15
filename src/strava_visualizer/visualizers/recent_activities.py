"""Recent activities tabular visualizer."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from ..database.queries import get_recent_activities
from ..utils.formatters import (
    DEFAULT_DATE_FORMAT,
    format_date,
    format_distance,
    format_duration,
    format_elevation,
    truncate_text,
)
from ._rendering import print_empty_notice, print_section_header

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig

MAX_ACTIVITY_NAME_LENGTH = 30
COLUMN_GAP = "  "
_TABLE_HEADERS = ("Date", "Type", "Distance", "Time", "Elevation", "Name")


def show_recent_activities(
    conn: sqlite3.Connection,
    limit: int = 10,
    config: StravaConfig | None = None,
) -> None:
    """Render the most recent activities in a dynamically aligned terminal table."""
    activities = get_recent_activities(conn, limit, config)

    print_section_header(f"RECENT ACTIVITIES (Last {limit})")
    if not activities:
        print_empty_notice("No activities found.")
        return

    date_format = config.get_date_format() if config else DEFAULT_DATE_FORMAT

    formatted_rows = [
        (
            format_date(activity["start_date"], date_format),
            activity["type"] or "Unknown",
            format_distance(activity["distance"]),
            format_duration(activity["moving_time"]),
            format_elevation(activity["total_elevation_gain"]),
            truncate_text(activity["name"] or "Unnamed Activity", MAX_ACTIVITY_NAME_LENGTH),
        )
        for activity in activities
    ]

    # Measure every column except the trailing 'Name' column so we never emit
    # unnecessary trailing whitespace at the end of terminal lines.
    fixed_col_widths = [
        max(len(_TABLE_HEADERS[col]), *(len(row[col]) for row in formatted_rows))
        for col in range(len(_TABLE_HEADERS) - 1)
    ]

    def _format_row(cols: tuple[str, ...]) -> str:
        aligned_prefix = COLUMN_GAP.join(
            f"{cols[i]:<{fixed_col_widths[i]}}" for i in range(len(fixed_col_widths))
        )
        return f"{aligned_prefix}{COLUMN_GAP}{cols[-1]}"

    header_line = _format_row(_TABLE_HEADERS)
    rendered_rows = [_format_row(row) for row in formatted_rows]
    separator_width = max(len(header_line), *(len(line) for line in rendered_rows))

    print(header_line)
    print("-" * separator_width)
    for line in rendered_rows:
        print(line)
    print()
