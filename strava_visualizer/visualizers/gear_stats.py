"""Gear statistics visualizer."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from ..database.queries import get_gear_stats
from ..utils.colors import Colors
from ..utils.formatters import format_distance, format_duration

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig


def show_gear_stats(conn: sqlite3.Connection, config: StravaConfig | None = None) -> None:
    """Render statistics by gear (bike)."""
    gear_stats = get_gear_stats(conn, config)

    print(f"{Colors.HEADER}{Colors.BOLD}=== GEAR STATISTICS ==={Colors.ENDC}")

    if not gear_stats:
        print(f"{Colors.WARNING}No gear data found.{Colors.ENDC}")
        print()
        return

    for gear in gear_stats:
        gear_name = gear["gear_name"] or f"Gear {gear['gear_id']}"
        distance = format_distance(gear["total_distance"])
        time = format_duration(gear["total_time"])

        print(f"{Colors.OKGREEN}{gear_name}:{Colors.ENDC}")
        print(f"  Activities: {gear['count']}")
        print(f"  Distance: {distance}")
        print(f"  Time: {time}")
        print()
