"""Command-line argument parser definition and custom type validators."""

from __future__ import annotations

import argparse
import os
import sys

# Sentinel distinguishing '--recent' (use configured default limit) from omitting
# '--recent' altogether (None) or passing an explicit integer '--recent N'.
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
    """Create and configure the CLI argument parser with grouped options."""
    prog = "python -m strava_visualizer" if os.path.basename(sys.argv[0]) == "__main__.py" else None
    parser = argparse.ArgumentParser(
        prog=prog,
        description="Visualize Strava activities from a local SQLite database",
    )
    parser.add_argument(
        "database",
        nargs="?",
        help="Path to SQLite database file (optional if configured via --set-db, --import-export, or --sync)",
    )

    sync_group = parser.add_argument_group("strava sync & import options")
    sync_group.add_argument(
        "--import-export",
        type=str,
        metavar="PATH",
        help="Import activities and gear from a Strava bulk export .zip or activities.csv (works on free accounts)",
    )
    sync_group.add_argument(
        "--sync",
        action="store_true",
        help="Sync latest activities and gear via Strava API (requires Strava subscription for API apps)",
    )
    sync_group.add_argument(
        "--full-sync",
        action="store_true",
        help="Re-sync all activities and gear via Strava API (picks up edits to older activities)",
    )

    viz_group = parser.add_argument_group("visualization options")
    viz_group.add_argument("--summary", action="store_true", help="Show overall summary")
    viz_group.add_argument("--types", action="store_true", help="Show activity types breakdown")
    viz_group.add_argument("--monthly", action="store_true", help="Show monthly statistics")
    viz_group.add_argument(
        "--year",
        type=int,
        help="Filter monthly stats by a specific year (use with --monthly or --all)",
    )
    viz_group.add_argument(
        "--recent",
        nargs="?",
        const=USE_CONFIG_DEFAULT,
        default=None,
        type=positive_int,
        metavar="N",
        help="Show N recent activities (uses config default if N is omitted)",
    )
    viz_group.add_argument("--gear", action="store_true", help="Show gear statistics")
    viz_group.add_argument("--records", action="store_true", help="Show personal records")
    viz_group.add_argument("--all", action="store_true", help="Show all visualizations")

    config_group = parser.add_argument_group("configuration options")
    config_group.add_argument("--config", action="store_true", help="Show current configuration")
    config_group.add_argument("--edit-config", action="store_true", help="Edit configuration file")
    config_group.add_argument("--set-db", type=str, metavar="PATH", help="Set default database path")
    config_group.add_argument(
        "--config-file",
        type=str,
        metavar="PATH",
        help="Path to custom configuration file",
    )

    return parser
