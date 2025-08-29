# Strava Offline Sqlite .schema

CREATE TABLE bike (id TEXT PRIMARY KEY, name TEXT, json TEXT);
CREATE TABLE activity (id INTEGER PRIMARY KEY, upload_id TEXT, name TEXT, start_date TEXT, moving_time INTEGER, elapsed_time INTEGER, distance REAL, total_elevation_gain REAL, gear_id TEXT, type TEXT, sport_type TEXT, commute BOOLEAN, trainer BOOLEAN, has_location_data BOOLEAN, json TEXT);
