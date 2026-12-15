"""ANSI terminal color helpers with TTY and NO_COLOR awareness.

Color escape sequences are exposed as class attributes on ``Colors`` so callers
can embed them directly in f-strings. Calling ``Colors.configure()`` or
``Colors.set_enabled(False)`` replaces all codes with empty strings cleanly.
"""

from __future__ import annotations

import os
import sys
from typing import Any

# Canonical ANSI escape codes stored separately so colors can be toggled on/off
# at runtime without losing the original definitions.
_ANSI_CODES: dict[str, str] = {
    "HEADER": "\033[95m",
    "OKBLUE": "\033[94m",
    "OKCYAN": "\033[96m",
    "OKGREEN": "\033[92m",
    "WARNING": "\033[93m",
    "FAIL": "\033[91m",
    "ENDC": "\033[0m",
    "BOLD": "\033[1m",
    "UNDERLINE": "\033[4m",
}


class Colors:
    """Mutable ANSI color code namespace for terminal output."""

    HEADER: str = _ANSI_CODES["HEADER"]
    OKBLUE: str = _ANSI_CODES["OKBLUE"]
    OKCYAN: str = _ANSI_CODES["OKCYAN"]
    OKGREEN: str = _ANSI_CODES["OKGREEN"]
    WARNING: str = _ANSI_CODES["WARNING"]
    FAIL: str = _ANSI_CODES["FAIL"]
    ENDC: str = _ANSI_CODES["ENDC"]
    BOLD: str = _ANSI_CODES["BOLD"]
    UNDERLINE: str = _ANSI_CODES["UNDERLINE"]

    @classmethod
    def set_enabled(cls, enabled: bool) -> None:
        """Enable or strip all ANSI color codes globally."""
        for attr, code in _ANSI_CODES.items():
            setattr(cls, attr, code if enabled else "")

    @classmethod
    def configure(cls, use_colors: bool = True, stream: Any = None) -> None:
        """Configure color output using config preference, NO_COLOR, and TTY checks.

        Follows https://no-color.org/: any non-empty NO_COLOR environment variable
        disables colors regardless of configuration or TTY state.
        """
        if stream is None:
            stream = sys.stdout
        no_color = bool(os.environ.get("NO_COLOR"))
        is_tty = hasattr(stream, "isatty") and stream.isatty()
        cls.set_enabled(bool(use_colors) and not no_color and is_tty)
