# Strava Visualizer Source Code Structure

This directory contains the `strava_visualizer` Python package (in the standard `src/` layout for `uv_build`).

## Directory Structure

```
src/strava_visualizer/
├── __init__.py              # Package exports & version
├── __main__.py              # Module entrypoint (`python -m strava_visualizer`)
├── cli/                     # Command-line interface components
│   ├── __init__.py
│   ├── argument_parser.py   # Command-line argument parsing & validation
│   └── main.py              # Main application orchestration
├── config/                  # Configuration management
│   ├── __init__.py
│   └── config_manager.py    # XDG config loading, saving, and validation
├── database/                # Database operations
│   ├── __init__.py
│   ├── connection.py        # Read-only SQLite connection & schema check
│   ├── filters.py           # Shared parameterized SQL filter builder
│   ├── queries.py           # Read-only SQL query functions
│   └── schema.py            # Default DB path & strava-offline schema creation
├── strava/                  # Strava API & export integration
│   ├── __init__.py
│   ├── auth.py              # Guided OAuth2 flow, token refresh, 0600 storage
│   ├── importer.py          # Bulk export .zip / activities.csv importer
│   └── sync.py              # Incremental/full batched activity & gear sync
├── utils/                   # Utility functions
│   ├── __init__.py
│   ├── colors.py            # ANSI color codes with TTY & NO_COLOR support
│   └── formatters.py        # Data formatting, truncation, and bar charts
├── visualizers/             # Terminal presentation modules
│   ├── __init__.py          # Re-exports all visualizers
│   ├── _rendering.py        # Shared header, empty-state, and bar-chart helpers
│   ├── activity_types.py    # Activity type breakdown charts
│   ├── gear_stats.py        # Gear/equipment statistics
│   ├── monthly_stats.py     # Monthly activity statistics
│   ├── personal_records.py  # Personal records display
│   ├── recent_activities.py # Dynamically aligned recent activities table
│   └── summary.py           # Overall activity summary
└── README.md                # This file
```
