"""Monthly statistics visualizer."""

from ..utils.colors import Colors
from ..utils.formatters import create_bar_chart


def show_monthly_stats(conn, year=None, config=None):
    """Show monthly activity statistics."""
    cursor = conn.cursor()
    
    # Use default year from config if not specified
    if year is None and config:
        default_year = config.get_filter_setting('default_year', '')
        if default_year:
            year = int(default_year)
    
    year_filter = f"AND strftime('%Y', start_date) = '{year}'" if year else ""
    
    cursor.execute(f"""
        SELECT 
            strftime('%Y-%m', start_date) as month,
            COUNT(*) as count,
            SUM(distance) as total_distance,
            SUM(moving_time) as total_time
        FROM activity 
        WHERE start_date IS NOT NULL {year_filter}
        GROUP BY strftime('%Y-%m', start_date)
        ORDER BY month
    """)
    
    monthly_data = cursor.fetchall()
    
    year_text = f" ({year})" if year else ""
    print(f"{Colors.HEADER}{Colors.BOLD}=== MONTHLY ACTIVITY STATS{year_text} ==={Colors.ENDC}")
    
    if not monthly_data:
        print(f"{Colors.WARNING}No data found for the specified period.{Colors.ENDC}")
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
    for line in create_bar_chart(monthly_distances, chart_width):
        print(f"  {line}")
    print()