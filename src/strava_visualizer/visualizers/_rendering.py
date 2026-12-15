"""Shared terminal rendering primitives used across all visualizers."""

from __future__ import annotations

from typing import Mapping

from ..utils.colors import Colors
from ..utils.formatters import create_bar_chart


def print_section_header(title: str) -> None:
    """Print a styled top-level section banner."""
    print(f"{Colors.HEADER}{Colors.BOLD}=== {title} ==={Colors.ENDC}")


def print_empty_notice(message: str) -> None:
    """Print a styled empty-state notice followed by a blank separator line."""
    print(f"{Colors.WARNING}{message}{Colors.ENDC}")
    print()


def print_bar_chart_section(
    title: str,
    data: Mapping[str | None, int | float | None],
    chart_width: int,
    *,
    value_format: str | None = None,
) -> None:
    """Print a titled, indented ASCII bar chart section."""
    print(f"{Colors.OKCYAN}{title}:{Colors.ENDC}")
    for line in create_bar_chart(data, chart_width, value_format=value_format):
        print(f"  {line}")
    print()
