"""Summary statistics visualizer."""

from ..utils.colors import Colors
from ..utils.formatters import format_distance, format_duration, format_elevation


def show_activity_summary(conn, config):
    """Get overall activity summary statistics."""
    cursor = conn.cursor()
    
    # Apply filters from config
    filters = []
    params = []
    
    if config.get_filter_setting('exclude_trainer', 'false').lower() == 'true':
        filters.append("trainer = 0 OR trainer IS NULL")
    
    if config.get_filter_setting('exclude_commute', 'false').lower() == 'true':
        filters.append("commute = 0 OR commute IS NULL")
    
    min_distance = float(config.get_filter_setting('min_distance', '0'))
    if min_distance > 0:
        filters.append("distance >= ?")
        params.append(min_distance)
    
    where_clause = " WHERE " + " AND ".join(filters) if filters else ""
    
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