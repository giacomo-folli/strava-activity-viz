"""Gear statistics visualizer."""

import sqlite3
from ..database.filters import build_activity_filters
from ..utils.colors import Colors
from ..utils.formatters import format_distance, format_duration


def show_gear_stats(conn, config=None):
    """Show statistics by gear (bike)."""
    cursor = conn.cursor()

    # Get bike names (gracefully handle databases without a bike table)
    bikes = {}
    try:
        cursor.execute("SELECT id, name FROM bike")
        bikes = {row['id']: row['name'] for row in cursor.fetchall()}
    except sqlite3.OperationalError:
        bikes = {}

    where_clause, params = build_activity_filters(
        config, extra_conditions=["gear_id IS NOT NULL"]
    )

    cursor.execute(f"""
        SELECT
            gear_id,
            COUNT(*) as count,
            SUM(distance) as total_distance,
            SUM(moving_time) as total_time
        FROM activity{where_clause}
        GROUP BY gear_id
        ORDER BY count DESC
    """, params)

    gear_stats = cursor.fetchall()

    print(f"{Colors.HEADER}{Colors.BOLD}=== GEAR STATISTICS ==={Colors.ENDC}")

    if not gear_stats:
        print(f"{Colors.WARNING}No gear data found.{Colors.ENDC}")
        print()
        return

    for gear in gear_stats:
        gear_name = bikes.get(gear['gear_id']) or f"Gear {gear['gear_id']}"
        distance = format_distance(gear['total_distance'] or 0)
        time = format_duration(gear['total_time'] or 0)

        print(f"{Colors.OKGREEN}{gear_name}:{Colors.ENDC}")
        print(f"  Activities: {gear['count']}")
        print(f"  Distance: {distance}")
        print(f"  Time: {time}")
        print()
