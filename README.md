# Strava Activities Visualizer

A modular Python CLI tool to visualize Strava activities from a local SQLite database in the terminal. Built with a clean, extensible architecture that separates concerns into distinct modules for easy maintenance and enhancement.

## Features

- **Activity Summary**: Overall statistics including total activities, distance, time, and elevation
- **Activity Types**: Breakdown by activity type (running, cycling, etc.) with ASCII bar charts
- **Monthly Statistics**: Monthly activity counts and distances with optional year filtering
- **Recent Activities**: List of most recent activities with key details
- **Gear Statistics**: Statistics by bike/gear used
- **Personal Records**: Longest distance, time, and highest elevation activities
- **Configuration Management**: Persistent settings with automatic config file creation
- **Flexible Filtering**: Exclude trainer activities, commutes, or set minimum distance thresholds
- **Colorized Output**: Terminal colors for better readability (configurable)
- **ASCII Bar Charts**: Visual representation of data in the terminal

## Project Structure

```
strava-visualizer/
├── main.py                 # Entry point script
├── src/                    # Main source package
│   ├── cli/               # Command-line interface
│   │   ├── main.py        # Main application logic
│   │   └── argument_parser.py  # CLI argument parsing
│   ├── config/            # Configuration management
│   │   └── config_manager.py   # Settings and config file handling
│   ├── database/          # Database operations
│   │   └── connection.py  # SQLite connection utilities
│   ├── utils/             # Utility functions
│   │   ├── colors.py      # Terminal color definitions
│   │   └── formatters.py  # Data formatting utilities
│   └── visualizers/       # Data visualization modules
│       ├── all_visualizers.py  # Convenience imports
│       ├── summary.py     # Activity summary statistics
│       ├── activity_types.py   # Activity type breakdown
│       ├── monthly_stats.py    # Monthly statistics
│       ├── recent_activities.py # Recent activities list
│       ├── gear_stats.py  # Gear/bike statistics
│       └── personal_records.py # Personal records
├── config_sample.ini       # Sample configuration file
├── db-schema.md           # Database schema documentation
└── requirements.txt       # Python dependencies (none - stdlib only)
```

## Database Schema

The tool expects a SQLite database with the following schema:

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

The tool supports a configuration file that stores your database path and other settings. The configuration file is automatically created at `~/.strava_visualizer/config.ini` on first run.

### Configuration Management

```bash
# Set default database path (so you don't need to specify it every time)
python main.py --set-db /path/to/your/strava.db

# View current configuration
python main.py --config

# Edit configuration file in your default editor
python main.py --edit-config
```

### Configuration Options

The configuration file supports the following sections and options:

**[Database]**
- `path`: Default database file path
- `auto_connect`: Auto-connect on startup (future feature)

**[Display]**
- `max_chart_width`: Maximum width for ASCII bar charts (default: 50)
- `default_recent_limit`: Default number of recent activities to show (default: 10)
- `use_colors`: Enable terminal colors (default: true)
- `date_format`: Date format for display (default: %Y-%m-%d)

**[Filters]**
- `default_year`: Default year for monthly statistics (empty = all years)
- `exclude_trainer`: Exclude trainer/indoor activities (default: false)
- `exclude_commute`: Exclude commute activities (default: false)
- `min_distance`: Minimum distance filter in meters (default: 0)

## Usage

### Basic Usage

```bash
# Show default summary and recent activities (using configured database)
python main.py

# Show default summary with specific database
python main.py /path/to/your/strava.db

# Show all visualizations
python main.py --all
```

### Specific Visualizations

```bash
# Show overall summary
python main.py /path/to/your/strava.db --summary

# Show activity types breakdown
python main.py /path/to/your/strava.db --types

# Show monthly statistics
python main.py /path/to/your/strava.db --monthly

# Show monthly statistics for specific year
python main.py /path/to/your/strava.db --monthly --year 2023

# Show recent activities (default: 10)
python main.py /path/to/your/strava.db --recent 20

# Show gear statistics
python main.py /path/to/your/strava.db --gear

# Show personal records
python main.py /path/to/your/strava.db --records
```

### Command Line Options

**Data Visualization:**
- `database`: Path to SQLite database file (optional if configured)
- `--summary`: Show overall summary statistics
- `--types`: Show activity types breakdown with bar charts
- `--monthly`: Show monthly statistics
- `--year YEAR`: Filter monthly stats by specific year
- `--recent N`: Show N recent activities (uses config default if not specified)
- `--gear`: Show statistics by gear/bike
- `--records`: Show personal records
- `--all`: Show all visualizations

**Configuration Management:**
- `--config`: Show current configuration settings
- `--edit-config`: Open configuration file in default editor
- `--set-db PATH`: Set default database path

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
Date         Type         Distance   Time       Elevation  Name
--------------------------------------------------------------------------------
2024-01-15   Ride         45.23 km   1h 32m 15s 456 m      Morning Ride to the Hills
2024-01-14   Run          8.50 km    35m 20s    89 m       Easy Recovery Run
2024-01-13   Ride         67.89 km   2h 18m 45s 892 m      Weekend Long Ride
```

## Installation

### Option 1: Direct Usage
1. Clone or download the repository
2. Run directly with Python 3:
   ```bash
   python main.py your_database.db
   ```

### Option 2: Package Installation
1. Clone the repository
2. Install as a package:
   ```bash
   pip install -e .
   ```
3. Use the installed command:
   ```bash
   strava-visualizer your_database.db
   ```

### Option 3: Development Setup
1. Clone the repository
2. Create a virtual environment (recommended):
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
3. Install in development mode:
   ```bash
   pip install -e .
   ```

## Requirements

- Python 3.6+
- No external dependencies (uses only Python standard library)
- SQLite database with Strava activity data

## Data Format Notes

- **Distances**: Stored in meters, displayed in km/m as appropriate
- **Times**: Stored in seconds, displayed in human-readable format (hours, minutes, seconds)
- **Dates**: Expected in ISO format (YYYY-MM-DD HH:MM:SS)
- **Elevation**: Stored and displayed in meters

## Troubleshooting

- Ensure your database file path is correct
- Check that your database has the expected schema
- Verify that the database file is readable
- For empty visualizations, check if your data has the expected field values (not NULL)