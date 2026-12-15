"""Tests for database connection handling and shared SQL filter builder."""

import contextlib
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from strava_visualizer.config.config_manager import StravaConfig
from strava_visualizer.database.connection import connect_to_db
from strava_visualizer.database.filters import build_activity_filters
from strava_visualizer.utils.colors import Colors


def _create_min_db(path: Path):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE activity (id INTEGER PRIMARY KEY, name TEXT)")
    conn.commit()
    conn.close()


class TestDatabase(unittest.TestCase):
    def setUp(self):
        Colors.set_enabled(False)
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmpdir.name)

    def tearDown(self):
        self.tmpdir.cleanup()
        Colors.set_enabled(True)

    def test_connect_readonly_and_special_filename(self):
        db_path = self.tmp_path / "my strava #1?.db"
        _create_min_db(db_path)

        conn = connect_to_db(str(db_path))
        try:
            with self.assertRaises(sqlite3.OperationalError):
                conn.execute("INSERT INTO activity (id, name) VALUES (1, 'Write Attempt')")
        finally:
            conn.close()

    def test_connect_rejects_non_sqlite_file(self):
        bad_file = self.tmp_path / "bad.txt"
        bad_file.write_text("not a sqlite database", encoding="utf-8")

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as ctx:
                connect_to_db(str(bad_file))
        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("Error connecting to database", err.getvalue())

    def test_connect_rejects_missing_activity_table(self):
        db_path = self.tmp_path / "wrong_schema.db"
        conn = sqlite3.connect(db_path)
        conn.execute("CREATE TABLE other (id INTEGER PRIMARY KEY)")
        conn.close()

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as ctx:
                connect_to_db(str(db_path))
        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("activity", err.getvalue())

    def test_build_activity_filters_parenthesizes_or_conditions(self):
        cfg = StravaConfig(config_dir=str(self.tmp_path / "cfg"))
        cfg.config["Filters"]["exclude_trainer"] = "true"
        cfg.config["Filters"]["exclude_commute"] = "true"
        cfg.config["Filters"]["min_distance"] = "1500"

        where, params = build_activity_filters(
            cfg, extra_conditions=["type IS NOT NULL", "strftime('%Y', start_date) = ?"], extra_params=["2024"]
        )
        self.assertEqual(
            where,
            " WHERE (type IS NOT NULL) AND (strftime('%Y', start_date) = ?) "
            "AND (trainer = 0 OR trainer IS NULL) AND (commute = 0 OR commute IS NULL) "
            "AND (distance >= ?)",
        )
        self.assertEqual(params, ["2024", 1500.0])


if __name__ == "__main__":
    unittest.main()
