# Strava Activities Visualizer

A modular Python CLI tool to sync and visualize your Strava activities in the terminal from a local SQLite database. Managed with [`uv`](https://docs.astral.sh/uv/).

## Features

- **Free Strava Archive Import (`--import-export`)**: Import Strava's official bulk export `.zip` or `activities.csv` directly into SQLite — works on free Strava accounts with zero API keys
- **Native Strava API Sync (`--sync` / `--full-sync`)**: Guided OAuth2 setup, automatic token refresh, incremental syncs, and bike/shoe gear syncing (requires an active Strava subscription on the API app owner's account)
- **Activity Summary**: Overall statistics including total activities, distance, time, and elevation
- **Activity Types**: Breakdown by activity type (running, cycling, etc.) with ASCII bar charts
- **Monthly Statistics**: Monthly activity counts and distances with optional year filtering
- **Recent Activities**: List of most recent activities in a dynamically aligned table
- **Gear Statistics**: Statistics by bike and running shoes used
- **Personal Records**: Longest distance, moving time, and highest elevation gain activities
- **Configuration Management**: Persistent XDG-compliant settings with automatic config file creation and `--config-file` override
- **Consistent Filtering**: Exclude trainer activities, commutes, or set minimum distance thresholds across all visualizations
- **Colorized Output**: Terminal colors for better readability (respects `use_colors`, `NO_COLOR`, and TTY detection)

## First-Time Quick Start

### Option A: Free Strava Account (Bulk Export Import — No API Needed)
1. On Strava, open **Settings → My Account → Download or Delete Your Account → Get Started → Request Your Archive**.
2. Download the `.zip` archive from Strava's email.
3. Import it directly (creates `~/.local/share/strava-visualizer/strava.db` and saves it to `config.ini` automatically):
```bash
uv run strava-visualizer --import-export ~/Downloads/export_123456.zip

# Or import and immediately render all charts:
uv run strava-visualizer --import-export ~/Downloads/export_123456.zip --all
```
You can also pass an extracted `activities.csv` directly. Re-running `--import-export` with a newer export safely updates existing activities and adds new ones.

### Option B: Live Strava API Sync (Requires Strava Subscription)
> **Note:** Strava requires the owner of a personal API application to have an active paid Strava subscription. Free accounts receive `403 Application Inactive` from Strava's API and should use Option A above.

1. Go to [https://www.strava.com/settings/api](https://www.strava.com/settings/api), create an app with **Authorization Callback Domain** set to `localhost`, and note your **Client ID** and **Client Secret**.
2. Run your first sync:
```bash
uv run strava-visualizer --sync
```
3. Explore your stats:
```bash
# Default view (summary + recent activities)
uv run strava-visualizer

# Sync latest activities and immediately show all charts
uv run strava-visualizer --sync --all

# Re-sync full history (picks up edited titles, types, or gear on older activities)
uv run strava-visualizer --full-sync
```

> Already have a `strava-offline` SQLite database? Point directly at it instead of syncing:
> `uv run strava-visualizer --set-db ~/.local/share/strava_offline/strava.sqlite`

## Project Structure

```
strava-activity-viz/
├── pyproject.toml                   # Project metadata, dependencies, uv_build config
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
│       │   ├── queries.py           # Decoupled SQL query functions
│       │   └── schema.py            # Default DB path & strava-offline schema creation
│       ├── strava/                  # Strava API & export integration
│       │   ├── auth.py              # Guided OAuth2 flow, token refresh, 0600 storage
│       │   ├── importer.py          # Bulk export .zip / activities.csv importer
│       │   └── sync.py              # Incremental/full batched activity & gear sync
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

## Configuration & Storage Locations

- **Config file**: `$XDG_CONFIG_HOME/strava-visualizer/config.ini` (default `~/.config/strava-visualizer/config.ini`, with automatic fallback to legacy `~/.strava_visualizer/config.ini`). Override with `--config-file PATH`.
- **Strava credentials & tokens**: `credentials.json` alongside `config.ini` (`0600` permissions; never shown by `--config`).
- **Default SQLite database**: `$XDG_DATA_HOME/strava-visualizer/strava.db` (default `~/.local/share/strava-visualizer/strava.db`).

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

## Command Line Options

**Strava Sync & Import Options:**
- `--import-export PATH`: Import activities and gear from a Strava bulk export `.zip` or `activities.csv` (works on free accounts)
- `--sync`: Sync latest activities and gear via Strava API (requires Strava subscription for API apps)
- `--full-sync`: Re-sync complete Strava history via Strava API (picks up edits to older activities)

**Visualization Options:**
- `database`: Path to SQLite database file (optional if configured via `--sync` or `--set-db`)
- `--summary`: Show overall summary statistics
- `--types`: Show activity types breakdown with bar charts
- `--monthly`: Show monthly statistics
- `--year YEAR`: Filter monthly stats by specific year (use with `--monthly` or `--all`)
- `--recent [N]`: Show N recent activities (uses config default if N is omitted)
- `--gear`: Show statistics by gear/bike/shoes
- `--records`: Show personal records
- `--all`: Show all visualizations

**Configuration Options:**
- `--config`: Show current configuration settings
- `--edit-config`: Open configuration file in default editor
- `--set-db PATH`: Set default database path
- `--config-file PATH`: Path to custom configuration file

## Global Installation & Testing

```bash
# Install globally on PATH via uv
uv tool install .
strava-visualizer --sync --all

# Run the automated test suite
uv run python -m unittest discover -s tests -v
```
