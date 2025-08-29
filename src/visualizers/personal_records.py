"""Personal records visualizer."""

from ..utils.colors import Colors
from ..utils.formatters import format_distance, format_duration, format_elevation


def show_personal_records(conn, config=None):
    """Show personal records (longest, fastest, etc.)."""
    cursor = conn.cursor()
    
    print(f"{Colors.HEADER}{Colors.BOLD}=== PERSONAL RECORDS ==={Colors.ENDC}")
    
    # Longest distance
    cursor.execute("""
        SELECT name, type, distance, start_date 
        FROM activity 
        WHERE distance IS NOT NULL 
        ORDER BY distance DESC 
        LIMIT 1
    """)
    longest = cursor.fetchone()
    
    if longest:
        print(f"{Colors.OKGREEN}Longest Distance:{Colors.ENDC}")
        print(f"  {format_distance(longest['distance'])} - {longest['name']} ({longest['type']}) on {longest['start_date'][:10]}")
        print()
    
    # Longest time
    cursor.execute("""
        SELECT name, type, moving_time, start_date 
        FROM activity 
        WHERE moving_time IS NOT NULL 
        ORDER BY moving_time DESC 
        LIMIT 1
    """)
    longest_time = cursor.fetchone()
    
    if longest_time:
        print(f"{Colors.OKGREEN}Longest Time:{Colors.ENDC}")
        print(f"  {format_duration(longest_time['moving_time'])} - {longest_time['name']} ({longest_time['type']}) on {longest_time['start_date'][:10]}")
        print()
    
    # Highest elevation
    cursor.execute("""
        SELECT name, type, total_elevation_gain, start_date 
        FROM activity 
        WHERE total_elevation_gain IS NOT NULL 
        ORDER BY total_elevation_gain DESC 
        LIMIT 1
    """)
    highest_elevation = cursor.fetchone()
    
    if highest_elevation:
        print(f"{Colors.OKGREEN}Highest Elevation Gain:{Colors.ENDC}")
        print(f"  {format_elevation(highest_elevation['total_elevation_gain'])} - {highest_elevation['name']} ({highest_elevation['type']}) on {highest_elevation['start_date'][:10]}")
        print()