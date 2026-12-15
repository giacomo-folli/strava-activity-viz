"""Summary statistics visualizer."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from ..database.queries import get_activity_summary
from ..utils.colors import Colors
from ..utils.formatters import format_distance, format_duration, format_elevation

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig


def show_activity_summary(conn: sqlite3.Connection, config: StravaConfig | None = None) -> None:
    """Render overall activity summary statistics."""
    stats = get_activity_summary(conn, config)

    print(f"{Colors.HEADER}{Colors.BOLD}=== STRAVA ACTIVITIES SUMMARY ==={Colors.ENDC}")
    print(f"{Colors.OKBLUE}Total Activities:{Colors.ENDC} {stats['total_activities']}")
    print(f"{Colors.OKBLUE}Total Distance:{Colors.ENDC} {format_distance(stats['total_distance'])}")
    print(f"{Colors.OKBLUE}Total Moving Time:{Colors.ENDC} {format_duration(stats['total_moving_time'])}")
    print(f"{Colors.OKBLUE}Total Elapsed Time:{Colors.ENDC} {format_duration(stats['total_elapsed_time'])}")
    print(f"{Colors.OKBLUE}Total Elevation Gain:{Colors.ENDC} {format_elevation(stats['total_elevation'])}")
    print(f"{Colors.OKBLUE}Average Distance:{Colors.ENDC} {format_distance(stats['avg_distance'])}")
    print(f"{Colors.OKBLUE}Average Moving Time:{Colors.ENDC} {format_duration(stats['avg_moving_time'])}")
    print()
