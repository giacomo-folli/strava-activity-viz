"""Gear statistics visualizer."""

from ..utils.colors import Colors
from ..utils.formatters import format_distance, format_duration


def show_gear_stats(conn, config=None):
    """Show statistics by gear (bike)."""
    cursor = conn.cursor()
    
    # Get bike names
    cursor.execute("SELECT id, name FROM bike")
    bikes = {row['id']: row['name'] for row in cursor.fetchall()}
    
    cursor.execute("""
        SELECT 
            gear_id,
            COUNT(*) as count,
            SUM(distance) as total_distance,
            SUM(moving_time) as total_time
        FROM activity 
        WHERE gear_id IS NOT NULL
        GROUP BY gear_id 
        ORDER BY count DESC
    """)
    
    gear_stats = cursor.fetchall()
    
    print(f"{Colors.HEADER}{Colors.BOLD}=== GEAR STATISTICS ==={Colors.ENDC}")
    
    if not gear_stats:
        print(f"{Colors.WARNING}No gear data found.{Colors.ENDC}")
        return
    
    for gear in gear_stats:
        gear_name = bikes.get(gear['gear_id'], f"Gear {gear['gear_id']}")
        distance = format_distance(gear['total_distance'] or 0)
        time = format_duration(gear['total_time'] or 0)
        
        print(f"{Colors.OKGREEN}{gear_name}:{Colors.ENDC}")
        print(f"  Activities: {gear['count']}")
        print(f"  Distance: {distance}")
        print(f"  Time: {time}")
        print()