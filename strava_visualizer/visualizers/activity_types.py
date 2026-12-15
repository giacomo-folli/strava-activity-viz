"""Activity types breakdown visualizer."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from ..database.queries import get_activity_types
from ..utils.formatters import DEFAULT_CHART_WIDTH, METERS_PER_KM
from ._rendering import print_bar_chart_section, print_empty_notice, print_section_header

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig


def show_activity_types(conn: sqlite3.Connection, config: StravaConfig | None = None) -> None:
    """Render activity count and total distance bar charts grouped by activity type."""
    activities = get_activity_types(conn, config)

    print_section_header("ACTIVITIES BY TYPE")
    if not activities:
        print_empty_notice("No activity type data found.")
        return

    chart_width = config.get_chart_width() if config else DEFAULT_CHART_WIDTH

    type_counts = {row["type"]: row["count"] for row in activities}
    print_bar_chart_section("Activity Count", type_counts, chart_width)

    type_distances_km = {
        row["type"]: (row["total_distance"] or 0) / METERS_PER_KM
        for row in activities
    }
    print_bar_chart_section("Total Distance (km)", type_distances_km, chart_width, value_format=".2f")
