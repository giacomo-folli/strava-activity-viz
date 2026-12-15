"""Utility functions for formatting data display."""

from datetime import datetime


def format_date(date_str, date_format="%Y-%m-%d"):
    """Parse an ISO-like date/datetime string and format it using date_format."""
    if not date_str:
        return "N/A"

    raw = str(date_str).strip()
    if not raw:
        return "N/A"

    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    parsed = None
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


def format_duration(seconds):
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


def format_distance(meters):
    """Convert meters to human-readable distance."""
    if meters is None:
        return "N/A"

    if meters >= 1000:
        return f"{meters/1000:.2f} km"
    else:
        return f"{meters:.0f} m"


def format_elevation(meters):
    """Format elevation gain."""
    if meters is None:
        return "N/A"
    return f"{meters:.0f} m"


def create_bar_chart(data, max_width=50, show_values=True, value_format=None):
    """Create a simple ASCII bar chart."""
    if not data:
        return []

    max_width = max(0, max_width)
    numeric_values = [v for v in data.values() if v is not None]
    max_value = max(numeric_values) if numeric_values else 0
    lines = []

    for label, value in data.items():
        label_str = "Unknown" if label is None else str(label)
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
            line = f"{label_str:<15} {bar} {val_str}"
        else:
            line = f"{label_str:<15} {bar}"
        lines.append(line)

    return lines
