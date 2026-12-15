"""Main CLI application logic."""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys

from .argument_parser import USE_CONFIG_DEFAULT, create_argument_parser
from ..config.config_manager import StravaConfig
from ..database.connection import connect_to_db
from ..utils.colors import Colors
from ..visualizers import (
    show_activity_summary,
    show_activity_types,
    show_gear_stats,
    show_monthly_stats,
    show_personal_records,
    show_recent_activities,
)


def resolve_db_path(path: str) -> str:
    """Expand user tilde and resolve to an absolute path."""
    return os.path.abspath(os.path.expanduser(path))


def validate_db_file(path: str) -> None:
    """Ensure the given path points to an existing regular file."""
    if not os.path.exists(path):
        print(f"{Colors.FAIL}Error: Database file does not exist: {path}{Colors.ENDC}", file=sys.stderr)
        sys.exit(1)
    if not os.path.isfile(path):
        print(f"{Colors.FAIL}Error: Database path is not a file: {path}{Colors.ENDC}", file=sys.stderr)
        sys.exit(1)


def _has_visualization_args(args: argparse.Namespace) -> bool:
    """Return True if any visualization or database positional options were supplied."""
    return any([
        args.database,
        args.all,
        args.summary,
        args.types,
        args.monthly,
        args.year is not None,
        args.recent is not None,
        args.gear,
        args.records,
    ])


def handle_config_commands(args: argparse.Namespace, config: StravaConfig) -> bool:
    """Handle configuration-related commands."""
    if not any([args.set_db, args.edit_config, args.config]):
        return False

    if args.set_db:
        resolved_path = resolve_db_path(args.set_db)
        validate_db_file(resolved_path)
        config.set_db_path(resolved_path)
        print(f"{Colors.OKGREEN}Database path set to: {resolved_path}{Colors.ENDC}")

    if args.edit_config:
        if not config.edit_config():
            sys.exit(1)
        print(f"{Colors.OKGREEN}Configuration file saved/closed.{Colors.ENDC}")
        print(f"Location: {config.config_file}")

    if args.config:
        config.show_config()

    if _has_visualization_args(args):
        print(
            f"{Colors.WARNING}Warning: Visualization options are ignored when running configuration commands.{Colors.ENDC}",
            file=sys.stderr,
        )

    return True


def _format_cli_invocation(prog: str) -> str:
    """Format a user-facing command hint from parser.prog."""
    if prog.endswith(".py"):
        return f"python {prog}"
    return prog


def determine_database_path(
    args: argparse.Namespace,
    config: StravaConfig,
    prog: str = "strava-visualizer",
) -> str:
    """Determine the database path from arguments or config."""
    db_path = args.database
    if not db_path:
        db_path = config.get_db_path()
        if not db_path:
            cmd = _format_cli_invocation(prog)
            print(f"{Colors.FAIL}Error: No database path specified.{Colors.ENDC}", file=sys.stderr)
            print(f"Use: {Colors.OKBLUE}{cmd} <database_path>{Colors.ENDC}", file=sys.stderr)
            print(f"Or set default with: {Colors.OKBLUE}{cmd} --set-db <database_path>{Colors.ENDC}", file=sys.stderr)
            sys.exit(1)

    resolved_path = resolve_db_path(db_path)
    validate_db_file(resolved_path)
    return resolved_path


def run_visualizations(
    args: argparse.Namespace,
    conn: sqlite3.Connection,
    config: StravaConfig,
) -> None:
    """Run the requested visualizations."""
    if args.recent is None or args.recent is USE_CONFIG_DEFAULT:
        recent_limit = config.get_recent_limit()
    else:
        recent_limit = args.recent

    if args.year is not None and not (args.all or args.monthly):
        print(
            f"{Colors.WARNING}Warning: --year only applies to --monthly or --all and will be ignored.{Colors.ENDC}",
            file=sys.stderr,
        )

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

        # If no specific options, show summary and recent activities by default
        if not any([args.summary, args.types, args.monthly, args.recent is not None, args.gear, args.records]):
            show_activity_summary(conn, config)
            show_recent_activities(conn, recent_limit, config)


def main() -> None:
    """Main application entry point."""
    # Parse arguments first so --help and invalid args do not touch config files
    parser = create_argument_parser()
    args = parser.parse_args()

    # Configure default TTY/NO_COLOR behavior before loading config
    Colors.configure(use_colors=True)

    # Load configuration and apply configured color preference
    config = StravaConfig(config_file=args.config_file)
    Colors.configure(use_colors=config.use_colors())

    # Handle configuration commands
    if handle_config_commands(args, config):
        return

    # Determine database path
    db_path = determine_database_path(args, config, prog=parser.prog)

    # Connect to database
    conn = connect_to_db(db_path)

    try:
        run_visualizations(args, conn, config)
    except sqlite3.Error as e:
        print(f"{Colors.FAIL}Error querying database: {e}{Colors.ENDC}", file=sys.stderr)
        sys.exit(1)
    finally:
        conn.close()
