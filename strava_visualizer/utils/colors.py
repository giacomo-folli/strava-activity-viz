"""Terminal colors for better visualization."""

import os
import sys


_ANSI_CODES = {
    'HEADER': '\033[95m',
    'OKBLUE': '\033[94m',
    'OKCYAN': '\033[96m',
    'OKGREEN': '\033[92m',
    'WARNING': '\033[93m',
    'FAIL': '\033[91m',
    'ENDC': '\033[0m',
    'BOLD': '\033[1m',
    'UNDERLINE': '\033[4m',
}


class Colors:
    """ANSI color codes for terminal output."""
    HEADER = _ANSI_CODES['HEADER']
    OKBLUE = _ANSI_CODES['OKBLUE']
    OKCYAN = _ANSI_CODES['OKCYAN']
    OKGREEN = _ANSI_CODES['OKGREEN']
    WARNING = _ANSI_CODES['WARNING']
    FAIL = _ANSI_CODES['FAIL']
    ENDC = _ANSI_CODES['ENDC']
    BOLD = _ANSI_CODES['BOLD']
    UNDERLINE = _ANSI_CODES['UNDERLINE']

    @classmethod
    def set_enabled(cls, enabled):
        """Enable or disable ANSI color codes."""
        for attr, code in _ANSI_CODES.items():
            setattr(cls, attr, code if enabled else '')

    @classmethod
    def configure(cls, use_colors=True, stream=None):
        """Configure colors based on config setting, NO_COLOR env var, and TTY status."""
        if stream is None:
            stream = sys.stdout
        no_color = bool(os.environ.get('NO_COLOR'))
        is_tty = hasattr(stream, 'isatty') and stream.isatty()
        cls.set_enabled(bool(use_colors) and not no_color and is_tty)
