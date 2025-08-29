"""Main CLI application logic."""

import os
import sys

from .argument_parser import create_argument_parser
from ..config.config_manager import StravaConfig
from ..database.connection import connect_to_db
from ..utils.colors import Colors
from ..visualizers.all_visualizers import (
    show_activity_summary,
    show_activity_types,
    show_monthly_stats,
    show_recent_activities,
    show_gear_stats,
    show_personal_records
)


def handle_config_commands(args, config):
    """Handle configuration-related commands."""
    if args.config:
        config.show_config()
        return True
    
    if args.edit_config:
        config.edit_config()
        print(f"{Colors.OKGREEN}Configuration file opened for editing.{Colors.ENDC}")
        print(f"Location: {config.config_file}")
        return True
    
    if args.set_db:
        if os.path.exists(args.set_db):
            config.set_db_path(args.set_db)
            print(f"{Colors.OKGREEN}Database path set to: {args.set_db}{Colors.ENDC}")
        else:
            print(f"{Colors.FAIL}Error: Database file does not exist: {args.set_db}{Colors.ENDC}")
            sys.exit(1)
        return True
    
    return False


def determine_database_path(args, config):
    """Determine the database path from arguments or config."""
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
    
    return db_path


def run_visualizations(args, conn, config):
    """Run the requested visualizations."""
    # Get recent limit from config if not specified
    recent_limit = args.recent if args.recent is not None else config.get_recent_limit()
    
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


def main():
    """Main application entry point."""
    # Load configuration
    config = StravaConfig()
    
    # Parse arguments
    parser = create_argument_parser()
    args = parser.parse_args()
    
    # Handle configuration commands
    if handle_config_commands(args, config):
        return
    
    # Determine database path
    db_path = determine_database_path(args, config)
    
    # Connect to database
    conn = connect_to_db(db_path)
    
    try:
        run_visualizations(args, conn, config)
    finally:
        conn.close()