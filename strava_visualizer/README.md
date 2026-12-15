# Strava Visualizer Source Code Structure

This directory contains the modularized source code for the Strava Visualizer application.

## Directory Structure

```
src/
├── cli/                    # Command-line interface components
│   ├── __init__.py
│   ├── argument_parser.py  # Command-line argument parsing
│   └── main.py            # Main application logic
├── config/                 # Configuration management
│   ├── __init__.py
│   └── config_manager.py  # Configuration file handling
├── database/              # Database operations
│   ├── __init__.py
│   └── connection.py      # Database connection utilities
├── utils/                 # Utility functions
│   ├── __init__.py
│   ├── colors.py          # Terminal color definitions
│   └── formatters.py      # Data formatting utilities
├── visualizers/           # Data visualization modules
│   ├── __init__.py
│   ├── activity_types.py  # Activity type breakdown charts
│   ├── all_visualizers.py # Convenience import module
│   ├── gear_stats.py      # Gear/equipment statistics
│   ├── monthly_stats.py   # Monthly activity statistics
│   ├── personal_records.py # Personal records display
│   ├── recent_activities.py # Recent activities list
│   └── summary.py         # Overall activity summary
└── README.md              # This file
```

## Module Descriptions

### CLI (`cli/`)
- **argument_parser.py**: Defines command-line arguments and options
- **main.py**: Contains the main application logic, orchestrates all components

### Configuration (`config/`)
- **config_manager.py**: Handles loading, saving, and managing user configuration

### Database (`database/`)
- **connection.py**: Database connection utilities and error handling

### Utilities (`utils/`)
- **colors.py**: ANSI color codes for terminal output
- **formatters.py**: Functions for formatting data (time, distance, elevation, charts)

### Visualizers (`visualizers/`)
Each module handles a specific type of data visualization:
- **summary.py**: Overall activity statistics
- **activity_types.py**: Breakdown by activity type with bar charts
- **monthly_stats.py**: Monthly activity trends
- **recent_activities.py**: List of recent activities
- **gear_stats.py**: Statistics by gear/equipment
- **personal_records.py**: Personal best achievements
- **all_visualizers.py**: Convenience module for importing all visualizers

## Design Principles

1. **Separation of Concerns**: Each module has a single, well-defined responsibility
2. **Modularity**: Components can be easily tested and modified independently
3. **Reusability**: Utility functions and visualizers can be reused across the application
4. **Maintainability**: Clear structure makes the codebase easier to understand and maintain