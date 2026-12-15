"""Command line argument parsing."""

from __future__ import annotations

import argparse

USE_CONFIG_DEFAULT = object()


def positive_int(value: str) -> int:
    """Argparse type validator requiring a positive integer (>= 1)."""
    try:
        parsed = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"invalid int value: '{value}'")
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be a positive integer (>= 1)")
    return parsed


def create_argument_parser() -> argparse.ArgumentParser:
    """Create and configure the argument parser."""
    parser = argparse.ArgumentParser(description="Visualize Strava activities from local database")
    parser.add_argument("database", nargs='?', help="Path to SQLite database file")
    parser.add_argument("--summary", action="store_true", help="Show overall summary")
    parser.add_argument("--types", action="store_true", help="Show activity types breakdown")
    parser.add_argument("--monthly", action="store_true", help="Show monthly statistics")
    parser.add_argument("--year", type=int, help="Filter by specific year (use with --monthly or --all)")
    parser.add_argument(
        "--recent",
        nargs='?',
        const=USE_CONFIG_DEFAULT,
        default=None,
        type=positive_int,
        metavar="N",
        help="Show N recent activities (uses config default if N is omitted)",
    )
    parser.add_argument("--gear", action="store_true", help="Show gear statistics")
    parser.add_argument("--records", action="store_true", help="Show personal records")
    parser.add_argument("--all", action="store_true", help="Show all visualizations")

    # Configuration management options
    parser.add_argument("--config", action="store_true", help="Show current configuration")
    parser.add_argument("--edit-config", action="store_true", help="Edit configuration file")
    parser.add_argument("--set-db", type=str, help="Set default database path")
    parser.add_argument("--config-file", type=str, help="Path to custom configuration file")

    return parser
