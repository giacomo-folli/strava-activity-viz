"""Configuration management for Strava Visualizer."""

import os
import configparser
from ..utils.colors import Colors


class StravaConfig:
    """Manages configuration settings for the Strava Visualizer."""
    
    def __init__(self):
        self.config_dir = os.path.expanduser("~/.strava_visualizer")
        self.config_file = os.path.join(self.config_dir, "config.ini")
        self.config = configparser.ConfigParser(interpolation=None)
        self.load_config()
    
    def ensure_config_dir(self):
        """Ensure the config directory exists."""
        if not os.path.exists(self.config_dir):
            os.makedirs(self.config_dir)
    
    def load_config(self):
        """Load configuration from file or create default."""
        self.ensure_config_dir()
        
        if os.path.exists(self.config_file):
            self.config.read(self.config_file)
        else:
            self.create_default_config()
    
    def create_default_config(self):
        """Create default configuration file."""
        self.config['Database'] = {
            'path': '',
            'auto_connect': 'false'
        }
        
        self.config['Display'] = {
            'max_chart_width': '50',
            'default_recent_limit': '10',
            'use_colors': 'true',
            'date_format': '%Y-%m-%d'
        }
        
        self.config['Filters'] = {
            'default_year': '',
            'exclude_trainer': 'false',
            'exclude_commute': 'false',
            'min_distance': '0'
        }
        
        self.save_config()
    
    def save_config(self):
        """Save configuration to file."""
        self.ensure_config_dir()
        with open(self.config_file, 'w') as f:
            self.config.write(f)
    
    def get_db_path(self):
        """Get the configured database path."""
        return self.config.get('Database', 'path', fallback='')
    
    def set_db_path(self, path):
        """Set the database path."""
        self.config.set('Database', 'path', path)
        self.save_config()
    
    def get_display_setting(self, key, fallback=None):
        """Get a display setting."""
        return self.config.get('Display', key, fallback=fallback)
    
    def get_filter_setting(self, key, fallback=None):
        """Get a filter setting."""
        return self.config.get('Filters', key, fallback=fallback)
    
    def show_config(self):
        """Display current configuration."""
        print(f"{Colors.HEADER}{Colors.BOLD}=== CURRENT CONFIGURATION ==={Colors.ENDC}")
        print(f"{Colors.OKBLUE}Config file location:{Colors.ENDC} {self.config_file}")
        print()
        
        for section_name in self.config.sections():
            print(f"{Colors.OKCYAN}[{section_name}]{Colors.ENDC}")
            for key, value in self.config.items(section_name):
                print(f"  {key} = {value}")
            print()
    
    def edit_config(self):
        """Open config file in default editor."""
        if os.name == 'nt':  # Windows
            os.system(f'notepad "{self.config_file}"')
        elif os.name == 'posix':  # Unix/Linux/MacOS
            editor = os.environ.get('EDITOR', 'nano')
            os.system(f'{editor} "{self.config_file}"')
        else:
            print(f"{Colors.WARNING}Please edit the config file manually: {self.config_file}{Colors.ENDC}")
    
    def get_chart_width(self):
        """Get maximum chart width."""
        return int(self.get_display_setting('max_chart_width', '50'))
    
    def get_recent_limit(self):
        """Get default recent activities limit."""
        return int(self.get_display_setting('default_recent_limit', '10'))
    
    def use_colors(self):
        """Check if colors should be used."""
        return self.get_display_setting('use_colors', 'true').lower() == 'true'