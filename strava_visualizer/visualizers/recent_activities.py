"""Recent activities visualizer."""

from ..database.filters import build_activity_filters
from ..utils.colors import Colors
from ..utils.formatters import format_distance, format_duration, format_elevation


def show_recent_activities(conn, limit=10, config=None):
    """Show recent activities."""
    cursor = conn.cursor()
    where_clause, params = build_activity_filters(config)
    params.append(limit)

    cursor.execute(f"""
        SELECT
            name,
            type,
            start_date,
            distance,
            moving_time,
            total_elevation_gain
        FROM activity{where_clause}
        ORDER BY start_date DESC
        LIMIT ?
    """, params)

    activities = cursor.fetchall()

    print(f"{Colors.HEADER}{Colors.BOLD}=== RECENT ACTIVITIES (Last {limit}) ==={Colors.ENDC}")

    if not activities:
        print(f"{Colors.WARNING}No activities found.{Colors.ENDC}")
        print()
        return

    print(f"{'Date':<12} {'Type':<12} {'Distance':<10} {'Time':<10} {'Elevation':<10} {'Name'}")
    print("-" * 80)

    for activity in activities:
        date = activity['start_date'][:10] if activity['start_date'] else "N/A"
        activity_type = activity['type'] or "Unknown"
        distance = format_distance(activity['distance'] or 0)
        time = format_duration(activity['moving_time'] or 0)
        elevation = format_elevation(activity['total_elevation_gain'] or 0)
        name = activity['name'] or "Unnamed Activity"

        print(f"{date:<12} {activity_type:<12} {distance:<10} {time:<10} {elevation:<10} {name[:30]}")
    print()
