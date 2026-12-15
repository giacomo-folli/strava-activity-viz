"""Configuration management for Strava Visualizer."""

from __future__ import annotations

import configparser
import os
from pathlib import Path
import shlex
import subprocess
import sys

from ..utils.colors import Colors


def resolve_default_config_file() -> str:
    """Resolve the default config.ini path using XDG conventions with legacy fallback."""
    if os.name == 'nt':
        base = Path(os.environ.get('APPDATA') or Path.home())
    else:
        xdg = os.environ.get('XDG_CONFIG_HOME', '').strip()
        base = Path(xdg).expanduser() if xdg else Path.home() / '.config'

    xdg_config = base / 'strava-visualizer' / 'config.ini'
    legacy_config = Path.home() / '.strava_visualizer' / 'config.ini'

    if xdg_config.exists():
        return str(xdg_config)
    if legacy_config.exists():
        return str(legacy_config)
    return str(xdg_config)


class StravaConfig:
    """Manages configuration settings for the Strava Visualizer."""

    def __init__(
        self,
        config_dir: str | Path | None = None,
        config_file: str | Path | None = None,
    ) -> None:
        if config_file is not None:
            resolved_file = Path(config_file).expanduser().resolve()
            self.config_file = str(resolved_file)
            self.config_dir = str(resolved_file.parent)
        elif config_dir is not None:
            resolved_dir = Path(config_dir).expanduser()
            self.config_dir = str(resolved_dir)
            self.config_file = str(resolved_dir / "config.ini")
        else:
            self.config_file = resolve_default_config_file()
            self.config_dir = str(Path(self.config_file).parent)

        self.config = configparser.ConfigParser(interpolation=None)
        self.load_config()

    def ensure_config_dir(self) -> None:
        """Ensure the config directory exists."""
        os.makedirs(self.config_dir, exist_ok=True)

    def load_config(self) -> None:
        """Load configuration from file or create default."""
        self.ensure_config_dir()

        if os.path.exists(self.config_file):
            try:
                self.config.read(self.config_file, encoding='utf-8')
            except configparser.Error as e:
                print(
                    f"{Colors.FAIL}Error: Failed to parse config file '{self.config_file}': {e}{Colors.ENDC}",
                    file=sys.stderr,
                )
                sys.exit(1)
        else:
            self.create_default_config()

    def create_default_config(self) -> None:
        """Create default configuration file."""
        self.config['Database'] = {
            'path': '',
        }

        self.config['Display'] = {
            'max_chart_width': '50',
            'default_recent_limit': '10',
            'use_colors': 'true',
            'date_format': '%Y-%m-%d',
        }

        self.config['Filters'] = {
            'default_year': '',
            'exclude_trainer': 'false',
            'exclude_commute': 'false',
            'min_distance': '0',
        }

        self.save_config()

    def save_config(self) -> None:
        """Save configuration to file."""
        self.ensure_config_dir()
        with open(self.config_file, 'w', encoding='utf-8') as f:
            self.config.write(f)

    def get_db_path(self) -> str:
        """Get the configured database path."""
        return self.config.get('Database', 'path', fallback='').strip()

    def set_db_path(self, path: str) -> None:
        """Set the database path."""
        if not self.config.has_section('Database'):
            self.config.add_section('Database')
        self.config.set('Database', 'path', path)
        self.save_config()

    def get_display_setting(self, key: str, fallback: str | None = None) -> str | None:
        """Get a display setting."""
        return self.config.get('Display', key, fallback=fallback)

    def get_filter_setting(self, key: str, fallback: str | None = None) -> str | None:
        """Get a filter setting."""
        return self.config.get('Filters', key, fallback=fallback)

    def show_config(self) -> None:
        """Display current configuration."""
        print(f"{Colors.HEADER}{Colors.BOLD}=== CURRENT CONFIGURATION ==={Colors.ENDC}")
        print(f"{Colors.OKBLUE}Config file location:{Colors.ENDC} {self.config_file}")
        print()

        for section_name in self.config.sections():
            print(f"{Colors.OKCYAN}[{section_name}]{Colors.ENDC}")
            for key, value in self.config.items(section_name):
                print(f"  {key} = {value}")
            print()

    def edit_config(self) -> bool:
        """Open config file in default editor. Returns True on success."""
        if os.name == 'nt':  # Windows
            cmd = ['notepad', self.config_file]
        elif os.name == 'posix':  # Unix/Linux/macOS
            editor = os.environ.get('EDITOR', '').strip() or 'nano'
            try:
                editor_args = shlex.split(editor)
            except ValueError as e:
                print(
                    f"{Colors.FAIL}Error: Invalid EDITOR value '{editor}': {e}{Colors.ENDC}",
                    file=sys.stderr,
                )
                return False
            if not editor_args:
                editor_args = ['nano']
            cmd = editor_args + [self.config_file]
        else:
            print(f"{Colors.WARNING}Please edit the config file manually: {self.config_file}{Colors.ENDC}")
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
        """Get maximum chart width."""
        raw = self.get_display_setting('max_chart_width', '50')
        try:
            width = int(raw or '')
            if width <= 0:
                raise ValueError("must be positive")
            return width
        except (TypeError, ValueError):
            print(
                f"{Colors.WARNING}Warning: Invalid max_chart_width '{raw}' in config; using default 50.{Colors.ENDC}",
                file=sys.stderr,
            )
            return 50

    def get_recent_limit(self) -> int:
        """Get default recent activities limit."""
        raw = self.get_display_setting('default_recent_limit', '10')
        try:
            limit = int(raw or '')
            if limit <= 0:
                raise ValueError("must be positive")
            return limit
        except (TypeError, ValueError):
            print(
                f"{Colors.WARNING}Warning: Invalid default_recent_limit '{raw}' in config; using default 10.{Colors.ENDC}",
                file=sys.stderr,
            )
            return 10

    def get_min_distance(self) -> float:
        """Get minimum distance filter in meters."""
        raw = self.get_filter_setting('min_distance', '0')
        try:
            value = float(raw or '')
            if value < 0:
                raise ValueError("must be non-negative")
            return value
        except (TypeError, ValueError):
            print(
                f"{Colors.WARNING}Warning: Invalid min_distance '{raw}' in config; using default 0.{Colors.ENDC}",
                file=sys.stderr,
            )
            return 0.0

    def get_default_year(self) -> int | None:
        """Get configured default year for monthly stats, or None."""
        raw = (self.get_filter_setting('default_year', '') or '').strip()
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
        """Check if trainer activities should be excluded."""
        return (self.get_filter_setting('exclude_trainer', 'false') or '').strip().lower() == 'true'

    def exclude_commute(self) -> bool:
        """Check if commute activities should be excluded."""
        return (self.get_filter_setting('exclude_commute', 'false') or '').strip().lower() == 'true'

    def use_colors(self) -> bool:
        """Check if colors should be used."""
        return (self.get_display_setting('use_colors', 'true') or '').strip().lower() == 'true'

    def get_date_format(self) -> str:
        """Get configured date display format."""
        fmt = (self.get_display_setting('date_format', '%Y-%m-%d') or '').strip()
        return fmt or '%Y-%m-%d'
