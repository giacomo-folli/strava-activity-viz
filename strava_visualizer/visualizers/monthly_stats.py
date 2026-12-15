"""Monthly statistics visualizer."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING

from ..database.queries import get_monthly_stats
from ..utils.colors import Colors
from ..utils.formatters import create_bar_chart

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig


def show_monthly_stats(
    conn: sqlite3.Connection,
    year: int | None = None,
    config: StravaConfig | None = None,
) -> None:
    """Render monthly activity statistics."""
    if year is None and config:
        year = config.get_default_year()

    monthly_data = get_monthly_stats(conn, year, config)

    year_text = f" ({year})" if year is not None else ""
    print(f"{Colors.HEADER}{Colors.BOLD}=== MONTHLY ACTIVITY STATS{year_text} ==={Colors.ENDC}")

    if not monthly_data:
        print(f"{Colors.WARNING}No data found for the specified period.{Colors.ENDC}")
        print()
        return

    chart_width = config.get_chart_width() if config else 50

    # Monthly counts
    monthly_counts = {row["month"]: row["count"] for row in monthly_data}
    print(f"{Colors.OKCYAN}Monthly Activity Count:{Colors.ENDC}")
    for line in create_bar_chart(monthly_counts, chart_width):
        print(f"  {line}")
    print()

    # Monthly distance
    monthly_distances = {row["month"]: (row["total_distance"] or 0) / 1000 for row in monthly_data}
    print(f"{Colors.OKCYAN}Monthly Distance (km):{Colors.ENDC}")
    for line in create_bar_chart(monthly_distances, chart_width, value_format=".2f"):
        print(f"  {line}")
    print()
