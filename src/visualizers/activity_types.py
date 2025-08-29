"""Activity types breakdown visualizer."""

from ..utils.colors import Colors
from ..utils.formatters import create_bar_chart


def show_activity_types(conn, config):
    """Show breakdown by activity type."""
    cursor = conn.cursor()
    
    # Apply filters from config
    filters = ["type IS NOT NULL"]
    params = []
    
    if config.get_filter_setting('exclude_trainer', 'false').lower() == 'true':
        filters.append("trainer = 0 OR trainer IS NULL")
    
    if config.get_filter_setting('exclude_commute', 'false').lower() == 'true':
        filters.append("commute = 0 OR commute IS NULL")
    
    min_distance = float(config.get_filter_setting('min_distance', '0'))
    if min_distance > 0:
        filters.append("distance >= ?")
        params.append(min_distance)
    
    where_clause = " WHERE " + " AND ".join(filters)
    
    cursor.execute(f"""
        SELECT 
            type,
            COUNT(*) as count,
            SUM(distance) as total_distance,
            SUM(moving_time) as total_time
        FROM activity 
        {where_clause}
        GROUP BY type 
        ORDER BY count DESC
    """, params)
    
    activities = cursor.fetchall()
    
    print(f"{Colors.HEADER}{Colors.BOLD}=== ACTIVITIES BY TYPE ==={Colors.ENDC}")
    
    # Count chart
    type_counts = {row['type']: row['count'] for row in activities}
    print(f"{Colors.OKCYAN}Activity Count:{Colors.ENDC}")
    chart_width = config.get_chart_width()
    for line in create_bar_chart(type_counts, chart_width):
        print(f"  {line}")
    print()
    
    # Distance chart
    type_distances = {row['type']: (row['total_distance'] or 0) / 1000 for row in activities}  # Convert to km
    print(f"{Colors.OKCYAN}Total Distance (km):{Colors.ENDC}")
    for line in create_bar_chart(type_distances, chart_width):
        print(f"  {line}")
    print()