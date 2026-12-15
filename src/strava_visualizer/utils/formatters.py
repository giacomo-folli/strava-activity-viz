"""Formatting utilities for dates, durations, distances, elevations, and bar charts."""

from __future__ import annotations

from datetime import datetime
from typing import Mapping

METERS_PER_KM = 1000
SECONDS_PER_HOUR = 3600
SECONDS_PER_MINUTE = 60

DEFAULT_DATE_FORMAT = "%Y-%m-%d"
DEFAULT_CHART_WIDTH = 50
DEFAULT_MIN_LABEL_WIDTH = 15
BAR_CHAR = "█"
ELLIPSIS = "..."

_FALLBACK_DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%d",
)


def truncate_text(text: str, max_length: int) -> str:
    """Truncate text to at most max_length characters, appending '...' when shortened."""
    if max_length <= 0:
        return ""
    if len(text) <= max_length:
        return text
    if max_length <= len(ELLIPSIS):
        return text[:max_length]
    return text[: max_length - len(ELLIPSIS)] + ELLIPSIS


def _parse_iso_date(raw: str) -> datetime | None:
    """Best-effort parser for Strava ISO-8601 and SQLite date/timestamp strings."""
    # Python < 3.11 datetime.fromisoformat() does not accept a trailing 'Z' UTC marker.
    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        return datetime.fromisoformat(normalized)
    except ValueError:
        pass

    for fmt in _FALLBACK_DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue

    # Last resort: parse just the leading YYYY-MM-DD date portion if present.
    try:
        return datetime.strptime(raw[:10], "%Y-%m-%d")
    except ValueError:
        return None


def format_date(date_str: str | None, date_format: str = DEFAULT_DATE_FORMAT) -> str:
    """Format an ISO-like date/datetime string with date_format, or 'N/A' if missing."""
    if not date_str:
        return "N/A"

    raw = str(date_str).strip()
    if not raw:
        return "N/A"

    parsed = _parse_iso_date(raw)
    if parsed is None:
        return raw[:10]

    try:
        return parsed.strftime(date_format)
    except ValueError:
        return parsed.strftime(DEFAULT_DATE_FORMAT)


def format_duration(seconds: int | float | None) -> str:
    """Convert seconds to a compact human-readable string (e.g. '1h 32m 15s')."""
    if seconds is None:
        return "N/A"

    # Round to whole seconds so float averages from SQLite AVG() never show decimals.
    total_seconds = int(round(seconds))
    sign = "-" if total_seconds < 0 else ""
    total_seconds = abs(total_seconds)

    hours, remainder = divmod(total_seconds, SECONDS_PER_HOUR)
    minutes, secs = divmod(remainder, SECONDS_PER_MINUTE)

    if hours > 0:
        return f"{sign}{hours}h {minutes}m {secs}s"
    if minutes > 0:
        return f"{sign}{minutes}m {secs}s"
    return f"{sign}{secs}s"


def format_distance(meters: int | float | None) -> str:
    """Convert meters to kilometers (>= 1 km) or whole meters, with thousands separators."""
    if meters is None:
        return "N/A"

    if meters >= METERS_PER_KM:
        return f"{meters / METERS_PER_KM:,.2f} km"
    return f"{meters:,.0f} m"


def format_elevation(meters: int | float | None) -> str:
    """Format elevation gain in whole meters with thousands separators."""
    if meters is None:
        return "N/A"
    return f"{meters:,.0f} m"


def _format_chart_value(value: int | float | None, value_format: str | None) -> str:
    """Format a bar chart numeric value without leaking raw IEEE-754 float noise."""
    if value is None:
        return "N/A"
    if value_format:
        return format(value, value_format)
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def create_bar_chart(
    data: Mapping[str | None, int | float | None],
    max_width: int = DEFAULT_CHART_WIDTH,
    show_values: bool = True,
    value_format: str | None = None,
    min_label_width: int = DEFAULT_MIN_LABEL_WIDTH,
) -> list[str]:
    """Build horizontal ASCII bar-chart lines with dynamically aligned labels.

    Args:
        data: Mapping of category label to numeric metric value.
        max_width: Maximum bar length in characters for the largest value.
        show_values: Whether to append the formatted value after each bar.
        value_format: Optional Python format spec (e.g. '.2f') for displayed values.
        min_label_width: Minimum character width reserved for the label column.
    """
    if not data:
        return []

    max_width = max(0, max_width)
    entries = [("Unknown" if label is None else str(label), value) for label, value in data.items()]
    label_width = max(min_label_width, *(len(label) for label, _ in entries))

    numeric_values = [val for _, val in entries if val is not None]
    max_value = max(numeric_values) if numeric_values else 0

    lines: list[str] = []
    for label_str, value in entries:
        num_val = value or 0
        bar_length = int((num_val / max_value) * max_width) if max_value > 0 and num_val > 0 else 0
        bar = BAR_CHAR * bar_length

        if show_values:
            val_str = _format_chart_value(value, value_format)
            lines.append(f"{label_str:<{label_width}} {bar} {val_str}")
        else:
            lines.append(f"{label_str:<{label_width}} {bar}")

    return lines
