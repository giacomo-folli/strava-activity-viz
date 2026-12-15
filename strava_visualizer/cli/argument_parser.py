"""Command line argument parsing."""

import argparse


def create_argument_parser():
    """Create and configure the argument parser."""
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
    
    return parser