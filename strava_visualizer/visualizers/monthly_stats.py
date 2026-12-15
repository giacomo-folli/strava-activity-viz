"""Monthly activity statistics visualizer."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from ..database.queries import get_monthly_stats
from ..utils.formatters import DEFAULT_CHART_WIDTH, METERS_PER_KM
from ._rendering import print_bar_chart_section, print_empty_notice, print_section_header

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig


def show_monthly_stats(
    conn: sqlite3.Connection,
    year: int | None = None,
    config: StravaConfig | None = None,
) -> None:
    """Render monthly activity count and distance bar charts, optionally filtered by year."""
    if year is None and config:
        year = config.get_default_year()

    monthly_data = get_monthly_stats(conn, year, config)

    year_suffix = f" ({year})" if year is not None else ""
    print_section_header(f"MONTHLY ACTIVITY STATS{year_suffix}")

    if not monthly_data:
        print_empty_notice("No data found for the specified period.")
        return

    chart_width = config.get_chart_width() if config else DEFAULT_CHART_WIDTH

    monthly_counts = {row["month"]: row["count"] for row in monthly_data}
    print_bar_chart_section("Monthly Activity Count", monthly_counts, chart_width)

    monthly_distances_km = {
        row["month"]: (row["total_distance"] or 0) / METERS_PER_KM
        for row in monthly_data
    }
    print_bar_chart_section("Monthly Distance (km)", monthly_distances_km, chart_width, value_format=".2f")
