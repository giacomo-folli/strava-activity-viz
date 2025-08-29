"""Utility functions for formatting data display."""


def format_duration(seconds):
    """Convert seconds to human-readable duration."""
    if seconds is None:
        return "N/A"
    
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    
    if hours > 0:
        return f"{hours}h {minutes}m {secs}s"
    elif minutes > 0:
        return f"{minutes}m {secs}s"
    else:
        return f"{secs}s"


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


def create_bar_chart(data, max_width=50, show_values=True):
    """Create a simple ASCII bar chart."""
    if not data:
        return []
    
    max_value = max(data.values()) if data else 1
    lines = []
    
    for label, value in data.items():
        bar_length = int((value / max_value) * max_width) if max_value > 0 else 0
        bar = '█' * bar_length
        
        if show_values:
            line = f"{label:<15} {bar} {value}"
        else:
            line = f"{label:<15} {bar}"
        lines.append(line)
    
    return lines