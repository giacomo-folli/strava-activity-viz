"""Summary statistics visualizer."""

from ..database.filters import build_activity_filters
from ..utils.colors import Colors
from ..utils.formatters import format_distance, format_duration, format_elevation


def show_activity_summary(conn, config=None):
    """Get overall activity summary statistics."""
    cursor = conn.cursor()
    where_clause, params = build_activity_filters(config)

    # Basic stats
    cursor.execute(f"""
        SELECT
            COUNT(*) as total_activities,
            SUM(distance) as total_distance,
            SUM(moving_time) as total_moving_time,
            SUM(elapsed_time) as total_elapsed_time,
            SUM(total_elevation_gain) as total_elevation,
            AVG(distance) as avg_distance,
            AVG(moving_time) as avg_moving_time
        FROM activity{where_clause}
    """, params)

    stats = cursor.fetchone()

    print(f"{Colors.HEADER}{Colors.BOLD}=== STRAVA ACTIVITIES SUMMARY ==={Colors.ENDC}")
    print(f"{Colors.OKBLUE}Total Activities:{Colors.ENDC} {stats['total_activities']}")
    print(f"{Colors.OKBLUE}Total Distance:{Colors.ENDC} {format_distance(stats['total_distance'] or 0)}")
    print(f"{Colors.OKBLUE}Total Moving Time:{Colors.ENDC} {format_duration(stats['total_moving_time'] or 0)}")
    print(f"{Colors.OKBLUE}Total Elapsed Time:{Colors.ENDC} {format_duration(stats['total_elapsed_time'] or 0)}")
    print(f"{Colors.OKBLUE}Total Elevation Gain:{Colors.ENDC} {format_elevation(stats['total_elevation'] or 0)}")
    print(f"{Colors.OKBLUE}Average Distance:{Colors.ENDC} {format_distance(stats['avg_distance'] or 0)}")
    print(f"{Colors.OKBLUE}Average Moving Time:{Colors.ENDC} {format_duration(stats['avg_moving_time'] or 0)}")
    print()
