"""Tests for all six visualizers using an in-memory SQLite database."""

import contextlib
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from strava_visualizer.config.config_manager import StravaConfig
from strava_visualizer.database.queries import get_activity_summary, get_gear_stats, get_personal_records
from strava_visualizer.utils.colors import Colors
from strava_visualizer.visualizers import (
    show_activity_summary,
    show_activity_types,
    show_gear_stats,
    show_monthly_stats,
    show_personal_records,
    show_recent_activities,
)


def _create_memory_db(include_bike=True, rows=None, bikes=None):
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    if include_bike:
        conn.execute("CREATE TABLE bike (id TEXT PRIMARY KEY, name TEXT, json TEXT)")
        if bikes:
            conn.executemany("INSERT INTO bike (id, name, json) VALUES (?, ?, NULL)", bikes)
    conn.execute(
        """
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
        )
        """
    )
    if rows:
        conn.executemany(
            """
            INSERT INTO activity (
                id, name, start_date, moving_time, elapsed_time,
                distance, total_elevation_gain, gear_id, type, commute, trainer
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
    conn.commit()
    return conn


def _capture_stdout(fn, *args, **kwargs):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        fn(*args, **kwargs)
    return buf.getvalue()


class TestVisualizers(unittest.TestCase):
    def setUp(self):
        Colors.set_enabled(False)
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmpdir.name)
        self.config = StravaConfig(config_dir=str(self.tmp_path / "cfg"))

    def tearDown(self):
        self.tmpdir.cleanup()
        Colors.set_enabled(True)

    def test_filters_consistent_across_all_visualizers(self):
        self.config.config["Filters"]["exclude_trainer"] = "true"
        self.config.config["Filters"]["exclude_commute"] = "true"
        self.config.config["Filters"]["min_distance"] = "1000"

        conn = _create_memory_db(
            bikes=[("b1", "Road Bike"), ("b2", "Trainer Bike")],
            rows=[
                (1, "Clean Ride", "2024-03-10T08:00:00Z", 3600, 3700, 20000.0, 250.0, "b1", "Ride", 0, 0),
                (2, "Trainer Ride", "2024-03-11T08:00:00Z", 7200, 7300, 50000.0, 900.0, "b2", "Ride", None, 1),
                (3, "Commute Ride", "2024-03-12T08:00:00Z", 1800, 1900, 15000.0, 100.0, "b1", "Ride", 1, 0),
                (4, "Null Type Ride", "2024-03-13T08:00:00Z", 2400, 2500, 30000.0, 300.0, "b1", None, None, None),
                (5, "Short Walk", "2024-03-14T08:00:00Z", 600, 600, 500.0, 10.0, None, "Walk", 0, 0),
            ],
        )
        try:
            out_sum = _capture_stdout(show_activity_summary, conn, self.config)
            self.assertIn("Total Activities: 2", out_sum)
            self.assertIn("Total Distance: 50.00 km", out_sum)

            out_types = _capture_stdout(show_activity_types, conn, self.config)
            self.assertIn("Ride", out_types)
            self.assertIn("20.00", out_types)
            self.assertNotIn("Walk", out_types)
            self.assertNotIn("Unknown", out_types)

            out_monthly = _capture_stdout(show_monthly_stats, conn, 2024, self.config)
            self.assertIn("2024-03", out_monthly)
            self.assertIn(" 2\n", out_monthly)
            self.assertIn(" 50.00\n", out_monthly)

            out_recent = _capture_stdout(show_recent_activities, conn, 10, self.config)
            self.assertIn("Clean Ride", out_recent)
            self.assertIn("Null Type Ride", out_recent)
            self.assertNotIn("Trainer Ride", out_recent)
            self.assertNotIn("Commute Ride", out_recent)
            self.assertNotIn("Short Walk", out_recent)

            out_gear = _capture_stdout(show_gear_stats, conn, self.config)
            self.assertIn("Road Bike:", out_gear)
            self.assertIn("Activities: 2", out_gear)
            self.assertIn("Distance: 50.00 km", out_gear)
            self.assertNotIn("Trainer Bike", out_gear)

            out_pr = _capture_stdout(show_personal_records, conn, self.config)
            self.assertNotIn("Trainer Ride", out_pr)
            self.assertIn("30.00 km", out_pr)
            self.assertIn("1h 0m 0s", out_pr)
            self.assertIn("300 m", out_pr)
        finally:
            conn.close()

    def test_custom_date_format_applied(self):
        self.config.config["Display"]["date_format"] = "%d/%m/%Y"
        conn = _create_memory_db(
            rows=[
                (1, "Morning Ride", "2024-01-05T07:15:00Z", 1800, 1900, 12000.0, 120.0, None, "Ride", 0, 0),
            ]
        )
        try:
            out_recent = _capture_stdout(show_recent_activities, conn, 5, self.config)
            self.assertIn("05/01/2024", out_recent)

            out_pr = _capture_stdout(show_personal_records, conn, self.config)
            self.assertIn("on 05/01/2024", out_pr)
        finally:
            conn.close()

    def test_null_metrics_display_na_instead_of_zero(self):
        conn = _create_memory_db(
            bikes=[("b_null", None)],
            rows=[
                (1, None, None, None, None, None, None, "b_null", None, 0, 0),
            ],
        )
        try:
            out_sum = _capture_stdout(show_activity_summary, conn, self.config)
            self.assertIn("Total Distance: N/A", out_sum)
            self.assertIn("Total Moving Time: N/A", out_sum)
            self.assertIn("Average Moving Time: N/A", out_sum)

            out_recent = _capture_stdout(show_recent_activities, conn, 5, self.config)
            self.assertIn("N/A", out_recent)
            self.assertIn("Unnamed Activity", out_recent)
            self.assertNotIn("0 m", out_recent)

            out_gear = _capture_stdout(show_gear_stats, conn, self.config)
            self.assertIn("Gear b_null:", out_gear)
            self.assertIn("Distance: N/A", out_gear)
            self.assertIn("Time: N/A", out_gear)
        finally:
            conn.close()

    def test_missing_bike_table_and_empty_db(self):
        conn = _create_memory_db(
            include_bike=False,
            rows=[
                (1, "Ride", "2024-06-01T10:00:00Z", 100, 100, 5000.0, 10.0, "g42", "Ride", 0, 0),
                (2, "Ride 2", "2024-06-02T10:00:00Z", 101, 101, 5000.0, 10.0, "g42", "Ride", 0, 0),
            ],
        )
        try:
            out_gear = _capture_stdout(show_gear_stats, conn, self.config)
            self.assertIn("Gear g42:", out_gear)

            out_sum = _capture_stdout(show_activity_summary, conn, self.config)
            self.assertNotIn(".0m", out_sum)
            self.assertNotIn(".5s", out_sum)
        finally:
            conn.close()

        empty_conn = _create_memory_db()
        try:
            self.assertIn("No activity type data found.", _capture_stdout(show_activity_types, empty_conn, self.config))
            self.assertIn("No personal records found.", _capture_stdout(show_personal_records, empty_conn, self.config))
            self.assertIn("No activities found.", _capture_stdout(show_recent_activities, empty_conn, 5, self.config))
            self.assertIn("No gear data found.", _capture_stdout(show_gear_stats, empty_conn, self.config))
            self.assertIn("No data found", _capture_stdout(show_monthly_stats, empty_conn, None, self.config))
        finally:
            empty_conn.close()

    def test_recent_table_dynamic_alignment_and_ellipsis(self):
        conn = _create_memory_db(
            rows=[
                (
                    1,
                    "A Very Long Mountain Bike Adventure Through The Alps",
                    "2024-07-10T06:00:00Z",
                    45296,
                    46000,
                    123456.0,
                    2450.0,
                    None,
                    "MountainBikeRide",
                    0,
                    0,
                ),
                (2, "Short Run", "2024-07-09T07:00:00Z", 1200, 1250, 4000.0, 45.0, None, "Run", 0, 0),
            ]
        )
        try:
            out = _capture_stdout(show_recent_activities, conn, 5, self.config)
            lines = [line for line in out.splitlines() if line.strip()]
            header_line = lines[1]
            row1 = lines[3]
            row2 = lines[4]
            self.assertEqual(header_line.index("Distance"), row1.index("123.46 km"))
            self.assertEqual(header_line.index("Distance"), row2.index("4.00 km"))
            self.assertIn("A Very Long Mountain Bike A...", row1)
        finally:
            conn.close()

    def test_query_layer_returns_structured_data(self):
        conn = _create_memory_db(
            bikes=[("b1", "Gravel Bike")],
            rows=[
                (1, "Gravel Spin", "2024-08-01T08:00:00Z", 3600, 3800, 42000.0, 600.0, "b1", "GravelRide", 0, 0),
            ],
        )
        try:
            summary = get_activity_summary(conn, self.config)
            self.assertEqual(summary["total_activities"], 1)
            self.assertEqual(summary["total_distance"], 42000.0)

            gear = get_gear_stats(conn, self.config)
            self.assertEqual(len(gear), 1)
            self.assertEqual(gear[0]["gear_name"], "Gravel Bike")

            prs = get_personal_records(conn, self.config)
            self.assertEqual(prs["longest_distance"]["name"], "Gravel Spin")
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
