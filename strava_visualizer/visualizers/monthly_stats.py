"""Monthly statistics visualizer."""

from ..database.filters import build_activity_filters
from ..utils.colors import Colors
from ..utils.formatters import create_bar_chart


def show_monthly_stats(conn, year=None, config=None):
    """Show monthly activity statistics."""
    cursor = conn.cursor()

    # Use default year from config if not specified
    if year is None and config:
        year = config.get_default_year()

    extra_conditions = ["start_date IS NOT NULL"]
    extra_params = []
    if year is not None:
        extra_conditions.append("strftime('%Y', start_date) = ?")
        extra_params.append(str(year))

    where_clause, params = build_activity_filters(
        config, extra_conditions=extra_conditions, extra_params=extra_params
    )

    cursor.execute(f"""
        SELECT
            strftime('%Y-%m', start_date) as month,
            COUNT(*) as count,
            SUM(distance) as total_distance,
            SUM(moving_time) as total_time
        FROM activity{where_clause}
        GROUP BY strftime('%Y-%m', start_date)
        ORDER BY month
    """, params)

    monthly_data = cursor.fetchall()

    year_text = f" ({year})" if year is not None else ""
    print(f"{Colors.HEADER}{Colors.BOLD}=== MONTHLY ACTIVITY STATS{year_text} ==={Colors.ENDC}")

    if not monthly_data:
        print(f"{Colors.WARNING}No data found for the specified period.{Colors.ENDC}")
        print()
        return

    chart_width = config.get_chart_width() if config else 50

    # Monthly counts
    monthly_counts = {row['month']: row['count'] for row in monthly_data}
    print(f"{Colors.OKCYAN}Monthly Activity Count:{Colors.ENDC}")
    for line in create_bar_chart(monthly_counts, chart_width):
        print(f"  {line}")
    print()

    # Monthly distance
    monthly_distances = {row['month']: (row['total_distance'] or 0) / 1000 for row in monthly_data}
    print(f"{Colors.OKCYAN}Monthly Distance (km):{Colors.ENDC}")
    for line in create_bar_chart(monthly_distances, chart_width, value_format=".2f"):
        print(f"  {line}")
    print()
