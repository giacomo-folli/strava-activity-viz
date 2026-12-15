"""Overall activity summary visualizer."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from ..database.queries import get_activity_summary
from ..utils.colors import Colors
from ..utils.formatters import format_distance, format_duration, format_elevation
from ._rendering import print_section_header

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig


def show_activity_summary(conn: sqlite3.Connection, config: StravaConfig | None = None) -> None:
    """Render aggregate totals and averages for all matching activities."""
    stats = get_activity_summary(conn, config)

    rows = (
        ("Total Activities", str(stats["total_activities"])),
        ("Total Distance", format_distance(stats["total_distance"])),
        ("Total Moving Time", format_duration(stats["total_moving_time"])),
        ("Total Elapsed Time", format_duration(stats["total_elapsed_time"])),
        ("Total Elevation Gain", format_elevation(stats["total_elevation"])),
        ("Average Distance", format_distance(stats["avg_distance"])),
        ("Average Moving Time", format_duration(stats["avg_moving_time"])),
    )

    print_section_header("STRAVA ACTIVITIES SUMMARY")
    for label, formatted_value in rows:
        print(f"{Colors.OKBLUE}{label}:{Colors.ENDC} {formatted_value}")
    print()
