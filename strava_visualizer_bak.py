#!/usr/bin/env python3
"""
Strava Activities Visualizer CLI Tool

A command-line tool to visualize Strava activities from a local SQLite database.
"""

import argparse
import sqlite3
import sys
import os
from datetime import datetime, timedelta
from collections import defaultdict, Counter
import json
import configparser

# Terminal colors for better visualization
class Colors:
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'

# Configuration management
class StravaConfig:
    def __init__(self):
        self.config_dir = os.path.expanduser("~/.strava_visualizer")
        self.config_file = os.path.join(self.config_dir, "config.ini")
        self.config = configparser.ConfigParser()
        self.load_config()
    
    def ensure_config_dir(self):
        """Ensure the config directory exists."""
        if not os.path.exists(self.config_dir):
            os.makedirs(self.config_dir)
    
    def load_config(self):
        """Load configuration from file or create default."""
        self.ensure_config_dir()
        
        if os.path.exists(self.config_file):
            self.config.read(self.config_file)
        else:
            self.create_default_config()
    
    def create_default_config(self):
        """Create default configuration file."""
        self.config['Database'] = {
            'path': '',
            'auto_connect': 'false'
        }
        
        self.config['Display'] = {
            'max_chart_width': '50',
            'default_recent_limit': '10',
            'use_colors': 'true',
            'date_format': '%Y-%m-%d'
        }
        
        self.config['Filters'] = {
            'default_year': '',
            'exclude_trainer': 'false',
            'exclude_commute': 'false',
            'min_distance': '0'
        }
        
        self.save_config()
    
    def save_config(self):
        """Save configuration to file."""
        self.ensure_config_dir()
        with open(self.config_file, 'w') as f:
            self.config.write(f)
    
    def get_db_path(self):
        """Get the configured database path."""
        return self.config.get('Database', 'path', fallback='')
    
    def set_db_path(self, path):
        """Set the database path."""
        self.config.set('Database', 'path', path)
        self.save_config()
    
    def get_display_setting(self, key, fallback=None):
        """Get a display setting."""
        return self.config.get('Display', key, fallback=fallback)
    
    def get_filter_setting(self, key, fallback=None):
        """Get a filter setting."""
        return self.config.get('Filters', key, fallback=fallback)
    
    def show_config(self):
        """Display current configuration."""
        print(f"{Colors.HEADER}{Colors.BOLD}=== CURRENT CONFIGURATION ==={Colors.ENDC}")
        print(f"{Colors.OKBLUE}Config file location:{Colors.ENDC} {self.config_file}")
        print()
        
        for section_name in self.config.sections():
            print(f"{Colors.OKCYAN}[{section_name}]{Colors.ENDC}")
            for key, value in self.config.items(section_name):
                print(f"  {key} = {value}")
            print()
    
    def edit_config(self):
        """Open config file in default editor."""
        if os.name == 'nt':  # Windows
            os.system(f'notepad "{self.config_file}"')
        elif os.name == 'posix':  # Unix/Linux/MacOS
            editor = os.environ.get('EDITOR', 'nano')
            os.system(f'{editor} "{self.config_file}"')
        else:
            print(f"{Colors.WARNING}Please edit the config file manually: {self.config_file}{Colors.ENDC}")
    
    def get_chart_width(self):
        """Get maximum chart width."""
        return int(self.get_display_setting('max_chart_width', '50'))
    
    def get_recent_limit(self):
        """Get default recent activities limit."""
        return int(self.get_display_setting('default_recent_limit', '10'))
    
    def use_colors(self):
        """Check if colors should be used."""
        return self.get_display_setting('use_colors', 'true').lower() == 'true'

def format_duration(seconds):
    """Convert seconds to human-readable duration."""
    if seconds is None:
        return "N/A"
    
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    
    if hours > 0:
        return f"{hours}h {minutes}m {secs}s"
    elif minutes > 0:
        return f"{minutes}m {secs}s"
    else:
        return f"{secs}s"

def format_distance(meters):
    """Convert meters to human-readable distance."""
    if meters is None:
        return "N/A"
    
    if meters >= 1000:
        return f"{meters/1000:.2f} km"
    else:
        return f"{meters:.0f} m"

def format_elevation(meters):
    """Format elevation gain."""
    if meters is None:
        return "N/A"
    return f"{meters:.0f} m"

def create_bar_chart(data, max_width=50, show_values=True):
    """Create a simple ASCII bar chart."""
    if not data:
        return []
    
    max_value = max(data.values()) if data else 1
    lines = []
    
    for label, value in data.items():
        bar_length = int((value / max_value) * max_width) if max_value > 0 else 0
        bar = '█' * bar_length
        
        if show_values:
            line = f"{label:<15} {bar} {value}"
        else:
            line = f"{label:<15} {bar}"
        lines.append(line)
    
    return lines

def connect_to_db(db_path):
    """Connect to the SQLite database."""
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        return conn
    except sqlite3.Error as e:
        print(f"{Colors.FAIL}Error connecting to database: {e}{Colors.ENDC}")
        sys.exit(1)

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

def show_recent_activities(conn, limit=10, config=None):
    """Show recent activities."""
    cursor = conn.cursor()
    cursor.execute("""
        SELECT 
            name,
            type,
            start_date,
            distance,
            moving_time,
            total_elevation_gain
        FROM activity 
        ORDER BY start_date DESC 
        LIMIT ?
    """, (limit,))
    
    activities = cursor.fetchall()
    
    print(f"{Colors.HEADER}{Colors.BOLD}=== RECENT ACTIVITIES (Last {limit}) ==={Colors.ENDC}")
    
    if not activities:
        print(f"{Colors.WARNING}No activities found.{Colors.ENDC}")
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

def main():
    # Load configuration
    config = StravaConfig()
    
    parser = argparse.ArgumentParser(description="Visualize Strava activities from local database")
    parser.add_argument("database", nargs='?', help="Path to SQLite database file")
    parser.add_argument("--summary", action="store_true", help="Show overall summary")
    parser.add_argument("--types", action="store_true", help="Show activity types breakdown")
    parser.add_argument("--monthly", action="store_true", help="Show monthly statistics")
    parser.add_argument("--year", type=int, help="Filter by specific year (use with --monthly)")
    parser.add_argument("--recent", type=int, help="Show recent activities")
    parser.add_argument("--gear", action="store_true", help="Show gear statistics")
    parser.add_argument("--records", action="store_true", help="Show personal records")
    parser.add_argument("--all", action="store_true", help="Show all visualizations")
    
    # Configuration management options
    parser.add_argument("--config", action="store_true", help="Show current configuration")
    parser.add_argument("--edit-config", action="store_true", help="Edit configuration file")
    parser.add_argument("--set-db", type=str, help="Set default database path")
    
    args = parser.parse_args()
    
    # Handle configuration commands
    if args.config:
        config.show_config()
        return
    
    if args.edit_config:
        config.edit_config()
        print(f"{Colors.OKGREEN}Configuration file opened for editing.{Colors.ENDC}")
        print(f"Location: {config.config_file}")
        return
    
    if args.set_db:
        if os.path.exists(args.set_db):
            config.set_db_path(args.set_db)
            print(f"{Colors.OKGREEN}Database path set to: {args.set_db}{Colors.ENDC}")
        else:
            print(f"{Colors.FAIL}Error: Database file does not exist: {args.set_db}{Colors.ENDC}")
            sys.exit(1)
        return
    
    # Determine database path
    db_path = args.database
    if not db_path:
        db_path = config.get_db_path()
        if not db_path:
            print(f"{Colors.FAIL}Error: No database path specified.{Colors.ENDC}")
            print(f"Use: {Colors.OKBLUE}python strava_visualizer.py <database_path>{Colors.ENDC}")
            print(f"Or set default with: {Colors.OKBLUE}python strava_visualizer.py --set-db <database_path>{Colors.ENDC}")
            sys.exit(1)
    
    if not os.path.exists(db_path):
        print(f"{Colors.FAIL}Error: Database file does not exist: {db_path}{Colors.ENDC}")
        sys.exit(1)
    
    # Connect to database
    conn = connect_to_db(db_path)
    
    # Get recent limit from config if not specified
    recent_limit = args.recent if args.recent is not None else config.get_recent_limit()
    
    try:
        if args.all:
            show_activity_summary(conn, config)
            show_activity_types(conn, config)
            show_monthly_stats(conn, args.year, config)
            show_recent_activities(conn, recent_limit, config)
            show_gear_stats(conn, config)
            show_personal_records(conn, config)
        else:
            if args.summary:
                show_activity_summary(conn, config)
            if args.types:
                show_activity_types(conn, config)
            if args.monthly:
                show_monthly_stats(conn, args.year, config)
            if args.recent is not None:
                show_recent_activities(conn, recent_limit, config)
            if args.gear:
                show_gear_stats(conn, config)
            if args.records:
                show_personal_records(conn, config)
            
            # If no specific options, show summary by default
            if not any([args.summary, args.types, args.monthly, args.recent is not None, args.gear, args.records]):
                show_activity_summary(conn, config)
                show_recent_activities(conn, 5, config)
    
    finally:
        conn.close()

if __name__ == "__main__":
    main()