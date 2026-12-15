"""Main CLI orchestration: argument handling, config commands, Strava sync, and visualization dispatch."""

from __future__ import annotations

import argparse
from contextlib import closing
import os
import sqlite3
import sys

from .argument_parser import USE_CONFIG_DEFAULT, create_argument_parser
from ..config.config_manager import StravaConfig
from ..database.connection import connect_to_db
from ..database.schema import ensure_database_schema, resolve_default_db_file
from ..strava.auth import StravaAuthError, get_authenticated_client
from ..strava.importer import StravaImportError, import_strava_export
from ..strava.sync import sync_strava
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
    """Expand a leading '~' and normalize to an absolute filesystem path."""
    return os.path.abspath(os.path.expanduser(path))


def validate_db_file(path: str) -> None:
    """Verify that ``path`` exists and points to a regular file, exiting on failure."""
    if not os.path.exists(path):
        print(f"{Colors.FAIL}Error: Database file does not exist: {path}{Colors.ENDC}", file=sys.stderr)
        sys.exit(1)
    if not os.path.isfile(path):
        print(f"{Colors.FAIL}Error: Database path is not a file: {path}{Colors.ENDC}", file=sys.stderr)
        sys.exit(1)


def _has_explicit_visualization_flags(args: argparse.Namespace) -> bool:
    """Return True if any explicit visualization flag was supplied."""
    return any([
        args.all,
        args.summary,
        args.types,
        args.monthly,
        args.recent is not None,
        args.gear,
        args.records,
    ])


def _has_non_config_args(args: argparse.Namespace) -> bool:
    """Return True if any visualization, sync, or database positional options were supplied."""
    return any([
        args.database,
        args.import_export,
        args.sync,
        args.full_sync,
        args.year is not None,
        _has_explicit_visualization_flags(args),
    ])


def handle_config_commands(args: argparse.Namespace, config: StravaConfig) -> bool:
    """Execute any requested configuration commands (--set-db, --edit-config, --config).

    Commands run in mutation-before-display order (--set-db -> --edit-config -> --config)
    so combining '--set-db <path> --config' prints the freshly updated configuration.

    Returns:
        True if a configuration command was handled (caller should exit), False otherwise.
    """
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

    if _has_non_config_args(args):
        print(
            f"{Colors.WARNING}Warning: Visualization options are ignored when running configuration commands.{Colors.ENDC}",
            file=sys.stderr,
        )

    return True


def _resolve_sync_database_path(args: argparse.Namespace, config: StravaConfig) -> str:
    """Resolve the target DB path for --sync, auto-configuring the default path if unset."""
    configured = args.database or config.get_db_path()
    if configured:
        resolved = resolve_db_path(configured)
        if os.path.isdir(resolved):
            print(f"{Colors.FAIL}Error: Database path is not a file: {resolved}{Colors.ENDC}", file=sys.stderr)
            sys.exit(1)
        return resolved

    default_path = resolve_db_path(resolve_default_db_file())
    config.set_db_path(default_path)
    print(f"{Colors.OKBLUE}Initialized default database path:{Colors.ENDC} {default_path}")
    return default_path


def handle_import_command(args: argparse.Namespace, config: StravaConfig) -> tuple[bool, str | None]:
    """Import a Strava bulk export (.zip or activities.csv) if --import-export was passed.

    Returns:
        (ran_import, db_path) so the caller can optionally proceed to visualizations.
    """
    if not args.import_export:
        return False, None

    db_path = _resolve_sync_database_path(args, config)
    print(f"{Colors.OKCYAN}Importing Strava export from: {args.import_export}{Colors.ENDC}")

    try:
        with closing(ensure_database_schema(db_path)) as conn:
            result = import_strava_export(args.import_export, conn)
    except StravaImportError as e:
        print(f"{Colors.FAIL}Error: {e}{Colors.ENDC}", file=sys.stderr)
        sys.exit(1)
    except sqlite3.Error as e:
        print(f"{Colors.FAIL}Error writing to database '{db_path}': {e}{Colors.ENDC}", file=sys.stderr)
        sys.exit(1)

    skipped_note = f" ({result.rows_skipped} invalid rows skipped)" if result.rows_skipped else ""
    print(
        f"{Colors.OKGREEN}Import complete: {result.activities_imported} activities and "
        f"{result.gear_imported} gear items imported{skipped_note}.{Colors.ENDC}"
    )
    print(f"Database: {db_path}")
    return True, db_path


def handle_sync_command(args: argparse.Namespace, config: StravaConfig) -> tuple[bool, str | None]:
    """Run Strava sync if --sync or --full-sync was requested.

    Returns:
        (ran_sync, db_path) so the caller can optionally proceed to visualizations.
    """
    if not (args.sync or args.full_sync):
        return False, None

    db_path = _resolve_sync_database_path(args, config)

    try:
        client, _ = get_authenticated_client(config)
    except StravaAuthError as e:
        print(f"{Colors.FAIL}Error: {e}{Colors.ENDC}", file=sys.stderr)
        sys.exit(1)

    mode_label = "full" if args.full_sync else "incremental"
    print(f"{Colors.OKCYAN}Starting {mode_label} Strava sync...{Colors.ENDC}")

    try:
        with closing(ensure_database_schema(db_path)) as conn:
            result = sync_strava(conn, client, full_sync=args.full_sync)
    except sqlite3.Error as e:
        print(f"{Colors.FAIL}Error writing to database '{db_path}': {e}{Colors.ENDC}", file=sys.stderr)
        sys.exit(1)

    if result.interrupted:
        print(f"{Colors.WARNING}{result.error_message}{Colors.ENDC}", file=sys.stderr)
        sys.exit(1)

    print(
        f"{Colors.OKGREEN}Sync complete: {result.activities_synced} activities and "
        f"{result.gear_synced} gear items synced.{Colors.ENDC}"
    )
    print(f"Database: {db_path}")
    return True, db_path


def _format_cli_invocation(prog: str) -> str:
    """Format a user-facing CLI usage prefix matching how the tool was invoked."""
    return f"python {prog}" if prog.endswith(".py") else prog


def determine_database_path(
    args: argparse.Namespace,
    config: StravaConfig,
    prog: str = "strava-visualizer",
) -> str:
    """Resolve and validate the SQLite database path from CLI args or saved config."""
    db_path = args.database or config.get_db_path()
    if not db_path:
        cmd = _format_cli_invocation(prog)
        print(f"{Colors.FAIL}Error: No database path specified.{Colors.ENDC}", file=sys.stderr)
        print(f"Import a free Strava archive: {Colors.OKBLUE}{cmd} --import-export <export.zip | activities.csv>{Colors.ENDC}", file=sys.stderr)
        print(f"Or sync via Strava API: {Colors.OKBLUE}{cmd} --sync{Colors.ENDC}", file=sys.stderr)
        print(f"Or specify an existing DB: {Colors.OKBLUE}{cmd} <database_path>{Colors.ENDC}", file=sys.stderr)
        print(f"Or set a default DB: {Colors.OKBLUE}{cmd} --set-db <database_path>{Colors.ENDC}", file=sys.stderr)
        sys.exit(1)

    resolved_path = resolve_db_path(db_path)
    validate_db_file(resolved_path)
    return resolved_path


def _resolve_recent_limit(args: argparse.Namespace, config: StravaConfig) -> int:
    """Determine the number of recent activities to show from CLI flag or config."""
    if args.recent is None or args.recent is USE_CONFIG_DEFAULT:
        return config.get_recent_limit()
    return args.recent


def run_visualizations(
    args: argparse.Namespace,
    conn: sqlite3.Connection,
    config: StravaConfig,
) -> None:
    """Dispatch the requested visualizations, defaulting to summary + recent activities."""
    recent_limit = _resolve_recent_limit(args, config)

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
        return

    if not _has_explicit_visualization_flags(args):
        show_activity_summary(conn, config)
        show_recent_activities(conn, recent_limit, config)
        return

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


def main() -> None:
    """Application entry point."""
    # Parse CLI arguments first so '--help' and syntax errors exit without creating config files.
    parser = create_argument_parser()
    args = parser.parse_args()

    # Apply TTY/NO_COLOR detection immediately so config parse errors never emit raw ANSI codes
    # when piped, then re-apply once the user's 'use_colors' preference has been loaded.
    Colors.configure(use_colors=True)
    config = StravaConfig(config_file=args.config_file)
    Colors.configure(use_colors=config.use_colors())

    if handle_config_commands(args, config):
        return

    ran_import, imported_db_path = handle_import_command(args, config)
    ran_sync, synced_db_path = handle_sync_command(args, config)
    if ran_import or ran_sync:
        if not _has_explicit_visualization_flags(args):
            if args.year is not None:
                print(
                    f"{Colors.WARNING}Warning: --year only applies to --monthly or --all and will be ignored.{Colors.ENDC}",
                    file=sys.stderr,
                )
            return
        db_path = synced_db_path or imported_db_path or determine_database_path(args, config, prog=parser.prog)
    else:
        db_path = determine_database_path(args, config, prog=parser.prog)

    with closing(connect_to_db(db_path)) as conn:
        try:
            run_visualizations(args, conn, config)
        except sqlite3.Error as e:
            print(f"{Colors.FAIL}Error querying database: {e}{Colors.ENDC}", file=sys.stderr)
            sys.exit(1)
