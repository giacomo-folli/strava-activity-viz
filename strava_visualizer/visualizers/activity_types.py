"""Activity types breakdown visualizer."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from ..database.queries import get_activity_types
from ..utils.colors import Colors
from ..utils.formatters import create_bar_chart

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig


def show_activity_types(conn: sqlite3.Connection, config: StravaConfig | None = None) -> None:
    """Render breakdown by activity type."""
    activities = get_activity_types(conn, config)

    print(f"{Colors.HEADER}{Colors.BOLD}=== ACTIVITIES BY TYPE ==={Colors.ENDC}")

    if not activities:
        print(f"{Colors.WARNING}No activity type data found.{Colors.ENDC}")
        print()
        return

    chart_width = config.get_chart_width() if config else 50

    # Count chart
    type_counts = {row["type"]: row["count"] for row in activities}
    print(f"{Colors.OKCYAN}Activity Count:{Colors.ENDC}")
    for line in create_bar_chart(type_counts, chart_width):
        print(f"  {line}")
    print()

    # Distance chart
    type_distances = {row["type"]: (row["total_distance"] or 0) / 1000 for row in activities}
    print(f"{Colors.OKCYAN}Total Distance (km):{Colors.ENDC}")
    for line in create_bar_chart(type_distances, chart_width, value_format=".2f"):
        print(f"  {line}")
    print()
