"""Utility functions for formatting data display."""

from __future__ import annotations

from datetime import datetime
from typing import Mapping


def truncate_text(text: str, max_length: int) -> str:
    """Truncate text to max_length characters, appending '...' if shortened."""
    if max_length <= 0:
        return ""
    if len(text) <= max_length:
        return text
    if max_length <= 3:
        return text[:max_length]
    return text[: max_length - 3] + "..."


def format_date(date_str: str | None, date_format: str = "%Y-%m-%d") -> str:
    """Parse an ISO-like date/datetime string and format it using date_format."""
    if not date_str:
        return "N/A"

    raw = str(date_str).strip()
    if not raw:
        return "N/A"

    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    parsed: datetime | None = None
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                parsed = datetime.strptime(raw, fmt)
                break
            except ValueError:
                continue

    if parsed is None:
        try:
            parsed = datetime.strptime(raw[:10], "%Y-%m-%d")
        except ValueError:
            return raw[:10]

    try:
        return parsed.strftime(date_format)
    except ValueError:
        return parsed.strftime("%Y-%m-%d")


def format_duration(seconds: int | float | None) -> str:
    """Convert seconds to human-readable duration."""
    if seconds is None:
        return "N/A"

    total_seconds = int(round(seconds))
    sign = "-" if total_seconds < 0 else ""
    total_seconds = abs(total_seconds)

    hours, remainder = divmod(total_seconds, 3600)
    minutes, secs = divmod(remainder, 60)

    if hours > 0:
        return f"{sign}{hours}h {minutes}m {secs}s"
    elif minutes > 0:
        return f"{sign}{minutes}m {secs}s"
    else:
        return f"{sign}{secs}s"


def format_distance(meters: int | float | None) -> str:
    """Convert meters to human-readable distance."""
    if meters is None:
        return "N/A"

    if meters >= 1000:
        return f"{meters / 1000:,.2f} km"
    else:
        return f"{meters:,.0f} m"


def format_elevation(meters: int | float | None) -> str:
    """Format elevation gain."""
    if meters is None:
        return "N/A"
    return f"{meters:,.0f} m"


def create_bar_chart(
    data: Mapping[str | None, int | float | None],
    max_width: int = 50,
    show_values: bool = True,
    value_format: str | None = None,
    min_label_width: int = 15,
) -> list[str]:
    """Create a simple ASCII bar chart with dynamic label alignment."""
    if not data:
        return []

    max_width = max(0, max_width)
    entries = [("Unknown" if label is None else str(label), value) for label, value in data.items()]
    label_width = max(min_label_width, *(len(label) for label, _ in entries))

    numeric_values = [v for _, v in entries if v is not None]
    max_value = max(numeric_values) if numeric_values else 0
    lines: list[str] = []

    for label_str, value in entries:
        num_val = value or 0
        bar_length = int((num_val / max_value) * max_width) if max_value > 0 and num_val > 0 else 0
        bar = '█' * bar_length

        if show_values:
            if value is None:
                val_str = "N/A"
            elif value_format:
                val_str = format(value, value_format)
            elif isinstance(value, float):
                val_str = f"{value:.2f}"
            else:
                val_str = str(value)
            line = f"{label_str:<{label_width}} {bar} {val_str}"
        else:
            line = f"{label_str:<{label_width}} {bar}"
        lines.append(line)

    return lines
