"""Personal records visualizer."""

from ..database.filters import build_activity_filters
from ..utils.colors import Colors
from ..utils.formatters import format_date, format_distance, format_duration, format_elevation


def _format_record_line(value_str, row, date_format):
    """Format a personal record detail line safely handling NULL columns."""
    name = row['name'] or "Unnamed Activity"
    activity_type = row['type'] or "Unknown"
    date = format_date(row['start_date'], date_format)
    return f"  {value_str} - {name} ({activity_type}) on {date}"


def show_personal_records(conn, config=None):
    """Show personal records (longest, fastest, etc.)."""
    cursor = conn.cursor()
    date_format = config.get_date_format() if config else "%Y-%m-%d"

    print(f"{Colors.HEADER}{Colors.BOLD}=== PERSONAL RECORDS ==={Colors.ENDC}")

    found_any = False

    # Longest distance
    where_clause, params = build_activity_filters(
        config, extra_conditions=["distance IS NOT NULL"]
    )
    cursor.execute(f"""
        SELECT name, type, distance, start_date
        FROM activity{where_clause}
        ORDER BY distance DESC
        LIMIT 1
    """, params)
    longest = cursor.fetchone()

    if longest:
        found_any = True
        print(f"{Colors.OKGREEN}Longest Distance:{Colors.ENDC}")
        print(_format_record_line(format_distance(longest['distance']), longest, date_format))
        print()

    # Longest time
    where_clause, params = build_activity_filters(
        config, extra_conditions=["moving_time IS NOT NULL"]
    )
    cursor.execute(f"""
        SELECT name, type, moving_time, start_date
        FROM activity{where_clause}
        ORDER BY moving_time DESC
        LIMIT 1
    """, params)
    longest_time = cursor.fetchone()

    if longest_time:
        found_any = True
        print(f"{Colors.OKGREEN}Longest Time:{Colors.ENDC}")
        print(_format_record_line(format_duration(longest_time['moving_time']), longest_time, date_format))
        print()

    # Highest elevation
    where_clause, params = build_activity_filters(
        config, extra_conditions=["total_elevation_gain IS NOT NULL"]
    )
    cursor.execute(f"""
        SELECT name, type, total_elevation_gain, start_date
        FROM activity{where_clause}
        ORDER BY total_elevation_gain DESC
        LIMIT 1
    """, params)
    highest_elevation = cursor.fetchone()

    if highest_elevation:
        found_any = True
        print(f"{Colors.OKGREEN}Highest Elevation Gain:{Colors.ENDC}")
        print(_format_record_line(format_elevation(highest_elevation['total_elevation_gain']), highest_elevation, date_format))
        print()

    if not found_any:
        print(f"{Colors.WARNING}No personal records found.{Colors.ENDC}")
        print()
