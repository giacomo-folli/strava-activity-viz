"""Activity types breakdown visualizer."""

from ..database.filters import build_activity_filters
from ..utils.colors import Colors
from ..utils.formatters import create_bar_chart


def show_activity_types(conn, config=None):
    """Show breakdown by activity type."""
    cursor = conn.cursor()
    where_clause, params = build_activity_filters(
        config, extra_conditions=["type IS NOT NULL"]
    )

    cursor.execute(f"""
        SELECT
            type,
            COUNT(*) as count,
            SUM(distance) as total_distance,
            SUM(moving_time) as total_time
        FROM activity{where_clause}
        GROUP BY type
        ORDER BY count DESC
    """, params)

    activities = cursor.fetchall()

    print(f"{Colors.HEADER}{Colors.BOLD}=== ACTIVITIES BY TYPE ==={Colors.ENDC}")

    if not activities:
        print(f"{Colors.WARNING}No activity type data found.{Colors.ENDC}")
        print()
        return

    chart_width = config.get_chart_width() if config else 50

    # Count chart
    type_counts = {row['type']: row['count'] for row in activities}
    print(f"{Colors.OKCYAN}Activity Count:{Colors.ENDC}")
    for line in create_bar_chart(type_counts, chart_width):
        print(f"  {line}")
    print()

    # Distance chart
    type_distances = {row['type']: (row['total_distance'] or 0) / 1000 for row in activities}  # Convert to km
    print(f"{Colors.OKCYAN}Total Distance (km):{Colors.ENDC}")
    for line in create_bar_chart(type_distances, chart_width, value_format=".2f"):
        print(f"  {line}")
    print()
