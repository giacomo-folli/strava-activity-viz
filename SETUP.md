# Strava Visualizer Setup Guide

A comprehensive guide to setting up and using the Strava Activities Visualizer - a modular Python CLI tool for analyzing your Strava data locally.

## Prerequisites

- **Python 3.6 or higher** (check with `python --version` or `python3 --version`)
- **SQLite database** containing your Strava activities data
- **Terminal/Command Prompt** access

## Project Structure Overview

The Strava Visualizer is built with a modular architecture:

```
strava-visualizer/
├── main.py                 # Entry point script
├── src/                    # Main source package
│   ├── cli/               # Command-line interface
│   ├── config/            # Configuration management
│   ├── database/          # Database operations
│   ├── utils/             # Utility functions
│   └── visualizers/       # Data visualization modules
├── config_sample.ini       # Sample configuration file
├── setup.py               # Package installation script
└── requirements.txt       # Dependencies (none - stdlib only)
```

## Installation Options

### Option 1: Direct Usage (Simplest)

1. Clone or download the repository:
   ```bash
   git clone <repository-url>
   cd strava-visualizer
   ```

2. Run directly with Python:
   ```bash
   python main.py --help
   ```

### Option 2: Package Installation (Recommended)

1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd strava-visualizer
   ```

2. Install as a package:
   ```bash
   pip install -e .
   ```

3. Use the installed command:
   ```bash
   strava-visualizer --help
   ```

### Option 3: Development Setup

1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd strava-visualizer
   ```

2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install in development mode:
   ```bash
   pip install -e .
   ```

## Quick Start

### Step 1: Verify Installation

Test that the tool works by running:

```bash
# If using direct method:
python main.py --help

# If installed as package:
strava-visualizer --help
```

You should see the help message with all available options.

### Step 2: Set Up Your Database Path

Set your default database path so you don't need to specify it every time:

```bash
# Direct usage:
python main.py --set-db /path/to/your/strava.db

# Package installation:
strava-visualizer --set-db /path/to/your/strava.db
```

**Examples:**
- Linux/macOS: `--set-db ~/data/strava.db`
- Windows: `--set-db C:\Users\YourName\data\strava.db`

### Step 3: Test Your Setup

Run a quick test to make sure everything works:

```bash
# Direct usage:
python main.py --summary

# Package installation:
strava-visualizer --summary
```

If you see activity statistics, you're all set! 🎉

## Database Setup

### Expected Database Schema

Your SQLite database should have these tables:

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

### Getting Your Strava Data

If you don't have a Strava database yet, you'll need to:

1. **Export your Strava data** from Strava's website:
   - Go to Settings → My Account → Download or Delete Your Account
   - Request a data export
   - Download the ZIP file when ready

2. **Convert to SQLite** (you'll need a separate tool or script for this)
   - The exported data comes as JSON files
   - You'll need to parse and import into SQLite with the expected schema

## Configuration

### View Current Configuration

```bash
# Direct usage:
python main.py --config

# Package installation:
strava-visualizer --config
```

### Edit Configuration

```bash
# Direct usage:
python main.py --edit-config

# Package installation:
strava-visualizer --edit-config
```

This opens the config file in your default editor:
- **Linux/macOS**: Uses `$EDITOR` environment variable (usually nano, vim, or code)
- **Windows**: Opens in Notepad

### Configuration File Location

The configuration file is stored at:
- **Linux/macOS**: `~/.strava_visualizer/config.ini`
- **Windows**: `C:\Users\YourName\.strava_visualizer\config.ini`

### Sample Configuration

```ini
[Database]
path = /home/user/strava.db
auto_connect = false

[Display]
max_chart_width = 60
default_recent_limit = 15
use_colors = true
date_format = %Y-%m-%d

[Filters]
default_year = 2024
exclude_trainer = false
exclude_commute = true
min_distance = 1000
```

## Usage Examples

### Basic Commands

```bash
# Show summary (uses configured database)
# Direct usage:
python main.py

# Package installation:
strava-visualizer

# Show all visualizations
# Direct usage:
python main.py --all

# Package installation:
strava-visualizer --all

# Show specific visualizations
# Direct usage:
python main.py --types --monthly --year 2024

# Package installation:
strava-visualizer --types --monthly --year 2024
```

### Override Database Path

```bash
# Use a different database temporarily
# Direct usage:
python main.py /path/to/other/database.db --summary

# Package installation:
strava-visualizer /path/to/other/database.db --summary
```

## Troubleshooting

### Common Issues

#### 1. "No database path specified"

**Problem**: You haven't set a default database path.

**Solution**:
```bash
# Direct usage:
python main.py --set-db /path/to/your/strava.db

# Package installation:
strava-visualizer --set-db /path/to/your/strava.db
```

#### 2. "Database file does not exist"

**Problem**: The specified database file path is incorrect.

**Solutions**:
- Check the file path is correct
- Verify the file exists: `ls /path/to/your/strava.db` (Linux/macOS) or `dir C:\path\to\your\strava.db` (Windows)
- Update the path:
  ```bash
  # Direct usage:
  python main.py --set-db /correct/path/to/strava.db
  
  # Package installation:
  strava-visualizer --set-db /correct/path/to/strava.db
  ```

#### 3. "No activities found" or empty charts

**Problem**: Database might be empty or have different schema.

**Solutions**:
- Check your database has data: Open with SQLite browser or run `sqlite3 your_database.db` then `.tables` and `SELECT COUNT(*) FROM activity;`
- Verify the schema matches the expected format
- Check if filters are too restrictive (edit config to disable filters)

#### 4. Permission errors

**Problem**: Can't write to config directory.

**Solutions**:
- Check directory permissions
- Run with appropriate user permissions
- Manually create directory: `mkdir -p ~/.strava_visualizer`

#### 5. Colors not showing

**Problem**: Terminal doesn't support colors or colors are disabled.

**Solutions**:
- Enable colors in config: Set `use_colors = true`
- Use a terminal that supports ANSI colors
- On Windows, use Windows Terminal or enable ANSI support

### Debug Mode

For troubleshooting, you can check your configuration:

```bash
# View all current settings
# Direct usage:
python main.py --config

# Package installation:
strava-visualizer --config

# Check if database is accessible
# Direct usage:
python main.py --summary

# Package installation:
strava-visualizer --summary
```

### Getting Help

If you encounter issues:

1. Check this troubleshooting section
2. Verify your database schema matches the expected format
3. Test with a simple command first: `python main.py --config` or `strava-visualizer --config`
4. Check file permissions and paths

## Advanced Setup

### Creating an Alias (Linux/macOS)

For direct usage, add to your `~/.bashrc` or `~/.zshrc`:

```bash
alias strava='python /path/to/strava-visualizer/main.py'
```

Then use: `strava --summary`

### Windows Batch File (Direct Usage)

Create `strava.bat`:

```batch
@echo off
python C:\path\to\strava-visualizer\main.py %*
```

Add the directory to your PATH, then use: `strava --summary`

### Package Installation Benefits

When installed as a package, you automatically get:
- Global `strava-visualizer` command
- Proper Python package structure
- Easy uninstallation with `pip uninstall strava-visualizer`

### Virtual Environment Setup

```bash
# Create virtual environment
python -m venv strava-env

# Activate it
source strava-env/bin/activate  # Linux/macOS
# or
strava-env\Scripts\activate     # Windows

# Install the package
pip install -e .

# Use the tool
strava-visualizer --summary
```

## Next Steps

Once you have the tool set up:

1. **Explore your data**: Try `strava-visualizer --all` or `python main.py --all`
2. **Customize settings**: Edit config with `strava-visualizer --edit-config`
3. **Set up regular usage**: Install as package for global access
4. **Filter your data**: Use the filter settings to focus on specific activities

## Configuration Reference

### Display Settings

| Setting | Description | Default | Example |
|---------|-------------|---------|---------|
| `max_chart_width` | Width of ASCII bar charts | 50 | 60 |
| `default_recent_limit` | Number of recent activities | 10 | 15 |
| `use_colors` | Enable terminal colors | true | false |
| `date_format` | Date display format | %Y-%m-%d | %d/%m/%Y |

### Filter Settings

| Setting | Description | Default | Example |
|---------|-------------|---------|---------|
| `default_year` | Default year for monthly stats | (empty) | 2024 |
| `exclude_trainer` | Exclude indoor/trainer activities | false | true |
| `exclude_commute` | Exclude commute activities | false | true |
| `min_distance` | Minimum distance in meters | 0 | 1000 |

---

**Happy analyzing! 🚴‍♂️🏃‍♀️📊**