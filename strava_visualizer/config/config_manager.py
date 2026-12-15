"""Configuration management for Strava Visualizer.

Handles locating, loading, validating, and editing the INI configuration file.
Default locations follow XDG Base Directory conventions on POSIX systems and
%APPDATA% on Windows, while preserving backwards compatibility with legacy
~/.strava_visualizer/config.ini files.
"""

from __future__ import annotations

import configparser
import os
from pathlib import Path
import shlex
import subprocess
import sys
from typing import Callable, TypeVar

from ..utils.colors import Colors

# Named defaults shared between initial config creation and fallback getters.
DEFAULT_CONFIG_DIR_NAME = "strava-visualizer"
LEGACY_CONFIG_DIR_NAME = ".strava_visualizer"
CONFIG_FILENAME = "config.ini"

DEFAULT_CHART_WIDTH = 50
DEFAULT_RECENT_LIMIT = 10
DEFAULT_MIN_DISTANCE = 0.0
DEFAULT_DATE_FORMAT = "%Y-%m-%d"
DEFAULT_POSIX_EDITOR = "nano"

_T = TypeVar("_T", int, float)


def resolve_default_config_file() -> str:
    """Resolve the default config.ini path using XDG conventions with legacy fallback.

    Resolution priority:
        1. Platform-standard XDG / %APPDATA% config file if it already exists.
        2. Legacy ~/.strava_visualizer/config.ini if it exists (preserves older setups).
        3. Platform-standard XDG / %APPDATA% path for brand-new installations.
    """
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home())
    else:
        xdg_home = os.environ.get("XDG_CONFIG_HOME", "").strip()
        base = Path(xdg_home).expanduser() if xdg_home else Path.home() / ".config"

    xdg_config = base / DEFAULT_CONFIG_DIR_NAME / CONFIG_FILENAME
    legacy_config = Path.home() / LEGACY_CONFIG_DIR_NAME / CONFIG_FILENAME

    if xdg_config.exists():
        return str(xdg_config)
    if legacy_config.exists():
        return str(legacy_config)
    return str(xdg_config)


class StravaConfig:
    """Manages reading, validating, and persisting Strava Visualizer settings."""

    def __init__(
        self,
        config_dir: str | Path | None = None,
        config_file: str | Path | None = None,
    ) -> None:
        """Initialize configuration from an explicit file, directory, or default path.

        Args:
            config_dir: Directory containing config.ini (used mainly by tests).
            config_file: Explicit path to a custom INI file (takes precedence over config_dir).
        """
        if config_file is not None:
            resolved_file = Path(config_file).expanduser().resolve()
            self.config_file = str(resolved_file)
            self.config_dir = str(resolved_file.parent)
        elif config_dir is not None:
            resolved_dir = Path(config_dir).expanduser()
            self.config_dir = str(resolved_dir)
            self.config_file = str(resolved_dir / CONFIG_FILENAME)
        else:
            self.config_file = resolve_default_config_file()
            self.config_dir = str(Path(self.config_file).parent)

        # Disable % interpolation so strftime tokens like '%Y-%m-%d' are read literally.
        self.config = configparser.ConfigParser(interpolation=None)
        self.load_config()

    def ensure_config_dir(self) -> None:
        """Create the parent configuration directory if it does not already exist."""
        os.makedirs(self.config_dir, exist_ok=True)

    def load_config(self) -> None:
        """Load configuration from disk, or generate a default config file if missing."""
        self.ensure_config_dir()

        if os.path.exists(self.config_file):
            try:
                self.config.read(self.config_file, encoding="utf-8")
            except configparser.Error as e:
                print(
                    f"{Colors.FAIL}Error: Failed to parse config file '{self.config_file}': {e}{Colors.ENDC}",
                    file=sys.stderr,
                )
                sys.exit(1)
        else:
            self.create_default_config()

    def create_default_config(self) -> None:
        """Populate default sections/values and write them to disk."""
        self.config["Database"] = {
            "path": "",
        }
        self.config["Display"] = {
            "max_chart_width": str(DEFAULT_CHART_WIDTH),
            "default_recent_limit": str(DEFAULT_RECENT_LIMIT),
            "use_colors": "true",
            "date_format": DEFAULT_DATE_FORMAT,
        }
        self.config["Filters"] = {
            "default_year": "",
            "exclude_trainer": "false",
            "exclude_commute": "false",
            "min_distance": "0",
        }
        self.save_config()

    def save_config(self) -> None:
        """Persist the current in-memory configuration to disk."""
        self.ensure_config_dir()
        with open(self.config_file, "w", encoding="utf-8") as f:
            self.config.write(f)

    def get_db_path(self) -> str:
        """Return the configured default database path (empty string if unset)."""
        return self.config.get("Database", "path", fallback="").strip()

    def set_db_path(self, path: str) -> None:
        """Update and persist the default database path."""
        # Guard against hand-edited config files where [Database] was removed.
        if not self.config.has_section("Database"):
            self.config.add_section("Database")
        self.config.set("Database", "path", path)
        self.save_config()

    def get_display_setting(self, key: str, fallback: str | None = None) -> str | None:
        """Read a raw string setting from the [Display] section."""
        return self.config.get("Display", key, fallback=fallback)

    def get_filter_setting(self, key: str, fallback: str | None = None) -> str | None:
        """Read a raw string setting from the [Filters] section."""
        return self.config.get("Filters", key, fallback=fallback)

    def _get_bool_setting(self, section: str, key: str, default: bool) -> bool:
        """Read a case-insensitive boolean flag ('true' vs everything else)."""
        fallback = "true" if default else "false"
        raw = self.config.get(section, key, fallback=fallback)
        return (raw or "").strip().lower() == "true"

    def _parse_numeric_setting(
        self,
        section: str,
        key: str,
        parser: Callable[[str], _T],
        default: _T,
        *,
        min_value: float | None = None,
        strict_min: bool = False,
    ) -> _T:
        """Parse and range-check a numeric INI value, warning and falling back on error."""
        raw = self.config.get(section, key, fallback=str(default))
        try:
            value = parser((raw or "").strip())
            if min_value is not None:
                too_small = value <= min_value if strict_min else value < min_value
                if too_small:
                    raise ValueError("value out of allowed range")
            return value
        except (TypeError, ValueError):
            default_display = int(default) if isinstance(default, float) and default.is_integer() else default
            print(
                f"{Colors.WARNING}Warning: Invalid {key} '{raw}' in config; "
                f"using default {default_display}.{Colors.ENDC}",
                file=sys.stderr,
            )
            return default

    def show_config(self) -> None:
        """Print the config file location and all current sections/keys to stdout."""
        print(f"{Colors.HEADER}{Colors.BOLD}=== CURRENT CONFIGURATION ==={Colors.ENDC}")
        print(f"{Colors.OKBLUE}Config file location:{Colors.ENDC} {self.config_file}")
        print()

        for section_name in self.config.sections():
            print(f"{Colors.OKCYAN}[{section_name}]{Colors.ENDC}")
            for key, value in self.config.items(section_name):
                print(f"  {key} = {value}")
            print()

    def _build_editor_command(self) -> list[str] | None:
        """Build an argument list for the user's preferred editor without invoking a shell."""
        if os.name == "nt":
            return ["notepad", self.config_file]

        if os.name == "posix":
            editor = os.environ.get("EDITOR", "").strip() or DEFAULT_POSIX_EDITOR
            try:
                # Split $EDITOR safely (supports flags like 'code --wait') without shell execution.
                editor_args = shlex.split(editor)
            except ValueError as e:
                print(
                    f"{Colors.FAIL}Error: Invalid EDITOR value '{editor}': {e}{Colors.ENDC}",
                    file=sys.stderr,
                )
                return None
            return (editor_args or [DEFAULT_POSIX_EDITOR]) + [self.config_file]

        print(f"{Colors.WARNING}Please edit the config file manually: {self.config_file}{Colors.ENDC}")
        return None

    def edit_config(self) -> bool:
        """Open the configuration file in the user's editor.

        Returns:
            True if the editor ran and exited with status 0, False otherwise.
        """
        cmd = self._build_editor_command()
        if cmd is None:
            return False

        try:
            result = subprocess.run(cmd, check=False)
        except FileNotFoundError:
            print(
                f"{Colors.FAIL}Error: Editor '{cmd[0]}' not found. "
                f"Set $EDITOR or edit manually: {self.config_file}{Colors.ENDC}",
                file=sys.stderr,
            )
            return False
        except OSError as e:
            print(
                f"{Colors.FAIL}Error: Failed to launch editor '{cmd[0]}': {e}{Colors.ENDC}",
                file=sys.stderr,
            )
            return False

        if result.returncode != 0:
            print(
                f"{Colors.FAIL}Error: Editor '{cmd[0]}' exited with status {result.returncode}.{Colors.ENDC}",
                file=sys.stderr,
            )
            return False

        return True

    def get_chart_width(self) -> int:
        """Return the configured max bar-chart width (> 0), or DEFAULT_CHART_WIDTH."""
        return self._parse_numeric_setting(
            "Display", "max_chart_width", int, DEFAULT_CHART_WIDTH, min_value=0, strict_min=True
        )

    def get_recent_limit(self) -> int:
        """Return the configured default recent-activity count (> 0), or DEFAULT_RECENT_LIMIT."""
        return self._parse_numeric_setting(
            "Display", "default_recent_limit", int, DEFAULT_RECENT_LIMIT, min_value=0, strict_min=True
        )

    def get_min_distance(self) -> float:
        """Return the configured minimum activity distance in meters (>= 0)."""
        return self._parse_numeric_setting(
            "Filters", "min_distance", float, DEFAULT_MIN_DISTANCE, min_value=0.0
        )

    def get_default_year(self) -> int | None:
        """Return the configured default year for monthly stats, or None if unset/invalid."""
        raw = (self.get_filter_setting("default_year", "") or "").strip()
        if not raw:
            return None
        try:
            return int(raw)
        except ValueError:
            print(
                f"{Colors.WARNING}Warning: Invalid default_year '{raw}' in config; ignoring.{Colors.ENDC}",
                file=sys.stderr,
            )
            return None

    def exclude_trainer(self) -> bool:
        """Return True when indoor/trainer activities should be filtered out."""
        return self._get_bool_setting("Filters", "exclude_trainer", default=False)

    def exclude_commute(self) -> bool:
        """Return True when commute activities should be filtered out."""
        return self._get_bool_setting("Filters", "exclude_commute", default=False)

    def use_colors(self) -> bool:
        """Return True when ANSI terminal colors are enabled in config."""
        return self._get_bool_setting("Display", "use_colors", default=True)

    def get_date_format(self) -> str:
        """Return the configured strftime date format, defaulting to '%Y-%m-%d'."""
        fmt = (self.get_display_setting("date_format", DEFAULT_DATE_FORMAT) or "").strip()
        return fmt or DEFAULT_DATE_FORMAT
