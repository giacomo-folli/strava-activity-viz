# Strava Activities Visualizer

A modular Python CLI tool to visualize Strava activities from a local SQLite database in the terminal. Managed with [`uv`](https://docs.astral.sh/uv/) and built using only the Python standard library.

## Features

- **Activity Summary**: Overall statistics including total activities, distance, time, and elevation
- **Activity Types**: Breakdown by activity type (running, cycling, etc.) with ASCII bar charts
- **Monthly Statistics**: Monthly activity counts and distances with optional year filtering
- **Recent Activities**: List of most recent activities in a dynamically aligned table
- **Gear Statistics**: Statistics by bike/gear used
- **Personal Records**: Longest distance, moving time, and highest elevation gain activities
- **Configuration Management**: Persistent XDG-compliant settings with automatic config file creation and `--config-file` override
- **Consistent Filtering**: Exclude trainer activities, commutes, or set minimum distance thresholds across all visualizations
- **Colorized Output**: Terminal colors for better readability (respects `use_colors`, `NO_COLOR`, and TTY detection)
- **ASCII Bar Charts**: Visual representation of data in the terminal

## Project Structure

```
strava-activity-viz/
├── pyproject.toml                   # Project metadata, uv_build config, and CLI entrypoint
├── uv.lock                          # Reproducible lockfile managed by uv
├── .python-version                  # Default Python version for uv
├── src/
│   └── strava_visualizer/           # Main source package (src layout)
│       ├── __init__.py              # Package exports & version
│       ├── __main__.py              # `python -m strava_visualizer` entrypoint
│       ├── cli/                     # Command-line interface
│       │   ├── main.py              # Main application orchestration
│       │   └── argument_parser.py   # CLI argument parsing & validation
│       ├── config/                  # Configuration management
│       │   └── config_manager.py    # XDG config loading, saving, and validation
│       ├── database/                # Database operations
│       │   ├── connection.py        # Read-only SQLite connection utilities
│       │   ├── filters.py           # Shared parameterized SQL filter builder
│       │   └── queries.py           # Decoupled SQL query functions
│       ├── utils/                   # Utility functions
│       │   ├── colors.py            # Terminal color definitions & TTY/NO_COLOR handling
│       │   └── formatters.py        # Data formatting & ASCII bar chart utilities
│       └── visualizers/             # Data visualization modules
│           ├── __init__.py          # Package exports
│           ├── _rendering.py        # Shared header, empty-state, and bar-chart helpers
│           ├── summary.py           # Activity summary statistics
│           ├── activity_types.py    # Activity type breakdown
│           ├── monthly_stats.py     # Monthly statistics
│           ├── recent_activities.py # Recent activities list
│           ├── gear_stats.py        # Gear/bike statistics
│           └── personal_records.py  # Personal records
├── tests/                           # Automated unittest suite
├── config_sample.ini                # Sample configuration file
└── db-schema.md                     # Database schema documentation
```

## Quick Start with `uv`

```bash
# Run directly inside the project (uv creates .venv and installs automatically)
uv run strava-visualizer --help

# Set your default Strava SQLite database path
uv run strava-visualizer --set-db /path/to/your/strava.db

# Show summary and recent activities
uv run strava-visualizer

# Install globally as a CLI tool on your PATH
uv tool install .
strava-visualizer --all
```

## Database Schema

The tool expects a SQLite database with the [`strava-offline`](https://github.com/liskin/strava-offline) schema:

```sql
CREATE TABLE bike (
    id TEXT PRIMARY KEY,
    name TEXT,
    json TEXT
);

CREATE TABLE activity (
    id INTEGER PRIMARY KEY,
    upload_id TEXT,
    name TEXT,
    start_date TEXT,
    moving_time INTEGER,
    elapsed_time INTEGER,
    distance REAL,
    total_elevation_gain REAL,
    gear_id TEXT,
    type TEXT,
    sport_type TEXT,
    commute BOOLEAN,
    trainer BOOLEAN,
    has_location_data BOOLEAN,
    json TEXT
);
```

## Configuration

The configuration file is stored at `$XDG_CONFIG_HOME/strava-visualizer/config.ini` (defaulting to `~/.config/strava-visualizer/config.ini` on Linux/macOS, or `%APPDATA%\strava-visualizer\config.ini` on Windows). If an existing legacy `~/.strava_visualizer/config.ini` is present, it is used automatically for backwards compatibility. You can also pass `--config-file PATH` to override the location.

### Configuration Management

```bash
# Set default database path (so you don't need to specify it every time)
uv run strava-visualizer --set-db /path/to/your/strava.db

# View current configuration
uv run strava-visualizer --config

# Edit configuration file in your default editor
uv run strava-visualizer --edit-config

# Use a custom configuration file
uv run strava-visualizer --config-file /path/to/custom.ini --summary
```

### Configuration Options

**[Database]**
- `path`: Default database file path

**[Display]**
- `max_chart_width`: Maximum width for ASCII bar charts (default: 50)
- `default_recent_limit`: Default number of recent activities to show (default: 10)
- `use_colors`: Enable terminal colors (default: true; disabled automatically on non-TTY streams or when `NO_COLOR` is set)
- `date_format`: Date format for display using `strftime` tokens (default: `%Y-%m-%d`)

**[Filters]**
- `default_year`: Default year for monthly statistics (empty = all years)
- `exclude_trainer`: Exclude trainer/indoor activities (default: false)
- `exclude_commute`: Exclude commute activities (default: false)
- `min_distance`: Minimum distance filter in meters (default: 0)

## Usage

### Basic Usage

```bash
# Show default summary and recent activities (using configured database)
uv run strava-visualizer

# Show default summary with specific database
uv run strava-visualizer /path/to/your/strava.db

# Show all visualizations
uv run strava-visualizer --all
```

### Specific Visualizations

```bash
# Show overall summary
uv run strava-visualizer /path/to/your/strava.db --summary

# Show activity types breakdown
uv run strava-visualizer /path/to/your/strava.db --types

# Show monthly statistics
uv run strava-visualizer /path/to/your/strava.db --monthly

# Show monthly statistics for specific year
uv run strava-visualizer /path/to/your/strava.db --monthly --year 2023

# Show recent activities (uses config default if N is omitted)
uv run strava-visualizer /path/to/your/strava.db --recent
uv run strava-visualizer /path/to/your/strava.db --recent 20

# Show gear statistics
uv run strava-visualizer /path/to/your/strava.db --gear

# Show personal records
uv run strava-visualizer /path/to/your/strava.db --records
```

### Command Line Options

**Visualization Options:**
- `database`: Path to SQLite database file (optional if configured)
- `--summary`: Show overall summary statistics
- `--types`: Show activity types breakdown with bar charts
- `--monthly`: Show monthly statistics
- `--year YEAR`: Filter monthly stats by specific year (use with `--monthly` or `--all`)
- `--recent [N]`: Show N recent activities (uses config default if N is omitted)
- `--gear`: Show statistics by gear/bike
- `--records`: Show personal records
- `--all`: Show all visualizations

**Configuration Options:**
- `--config`: Show current configuration settings
- `--edit-config`: Open configuration file in default editor
- `--set-db PATH`: Set default database path
- `--config-file PATH`: Path to custom configuration file

## Example Output

```
=== STRAVA ACTIVITIES SUMMARY ===
Total Activities: 156
Total Distance: 2,847.32 km
Total Moving Time: 98h 23m 45s
Total Elapsed Time: 112h 15m 30s
Total Elevation Gain: 28,456 m
Average Distance: 18.25 km
Average Moving Time: 37m 52s

=== ACTIVITIES BY TYPE ===
Activity Count:
  Ride            ████████████████████████████████████████████████████ 89
  Run             ████████████████████████████████ 45
  Hike            ████████ 12
  Walk            ████ 6
  VirtualRide     ██ 4

=== RECENT ACTIVITIES (Last 5) ===
Date        Type  Distance  Time        Elevation  Name
---------------------------------------------------------------------------
2024-01-15  Ride  45.23 km  1h 32m 15s  456 m      Morning Ride to the Hills
2024-01-14  Run   8.50 km   35m 20s     89 m       Easy Recovery Run
2024-01-13  Ride  67.89 km  2h 18m 45s  892 m      Weekend Long Ride
```

## Testing

Run the built-in test suite with `uv`:

```bash
uv run python -m unittest discover -s tests -v
```

## Requirements

- [`uv`](https://docs.astral.sh/uv/) (manages Python 3.9+ and the virtual environment automatically)
- No external runtime dependencies (uses only the Python standard library)
- SQLite database with Strava activity data

## Data Format Notes

- **Distances**: Stored in meters, displayed in km/m as appropriate
- **Times**: Stored in seconds, displayed in human-readable format (hours, minutes, seconds)
- **Dates**: ISO-8601 (`YYYY-MM-DDTHH:MM:SSZ` or `YYYY-MM-DD HH:MM:SS`), formatted according to `date_format`
- **Elevation**: Stored and displayed in meters
- **Database Access**: Opened in read-only mode
