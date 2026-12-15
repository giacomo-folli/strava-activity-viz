"""CLI integration tests."""

import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from strava_visualizer.cli.argument_parser import USE_CONFIG_DEFAULT, create_argument_parser
from strava_visualizer.config.config_manager import StravaConfig

REPO_ROOT = Path(__file__).resolve().parent.parent


def _create_sample_db(path: Path, count: int = 12):
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE bike (id TEXT PRIMARY KEY, name TEXT, json TEXT)")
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
    rows = [
        (i, f"Activity {i}", f"2024-01-{i:02d}T09:00:00Z", 1800, 1900, 5000.0 * i, 50.0, None, "Run", 0, 0)
        for i in range(1, count + 1)
    ]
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
    conn.close()


class TestCLI(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmpdir.name)
        self.env = os.environ.copy()
        self.env["HOME"] = str(self.tmp_path)
        self.env["XDG_CONFIG_HOME"] = str(self.tmp_path / ".config")
        self.db_path = self.tmp_path / "strava.db"
        _create_sample_db(self.db_path)

    def tearDown(self):
        self.tmpdir.cleanup()

    def _run(self, *args, cwd=None):
        return subprocess.run(
            [sys.executable, "-m", "strava_visualizer", *args],
            cwd=str(cwd or REPO_ROOT),
            capture_output=True,
            text=True,
            env=self.env,
        )

    def test_help_does_not_create_config_dir(self):
        res = self._run("--help")
        self.assertEqual(res.returncode, 0)
        self.assertFalse((self.tmp_path / ".strava_visualizer").exists())
        self.assertFalse((self.tmp_path / ".config" / "strava-visualizer").exists())

    def test_recent_argument_validation_and_optional_value(self):
        parser = create_argument_parser()
        self.assertIsNone(parser.parse_args([]).recent)
        self.assertIs(parser.parse_args(["--recent"]).recent, USE_CONFIG_DEFAULT)
        self.assertEqual(parser.parse_args(["--recent", "7"]).recent, 7)

        for bad in ("0", "-1", "abc"):
            res = self._run("--recent", bad)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("--recent", res.stderr)

    def test_default_view_respects_configured_recent_limit(self):
        cfg = StravaConfig(config_dir=str(self.tmp_path / ".config" / "strava-visualizer"))
        cfg.config["Display"]["default_recent_limit"] = "3"
        cfg.set_db_path(str(self.db_path))

        res = self._run()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("RECENT ACTIVITIES (Last 3)", res.stdout)
        # Non-TTY subprocess must NOT emit ANSI escape sequences
        self.assertNotIn("\033[", res.stdout)

    def test_recent_flag_without_value_uses_config_limit(self):
        cfg = StravaConfig(config_dir=str(self.tmp_path / ".config" / "strava-visualizer"))
        cfg.config["Display"]["default_recent_limit"] = "4"
        cfg.set_db_path(str(self.db_path))

        res = self._run("--recent")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("RECENT ACTIVITIES (Last 4)", res.stdout)

    def test_custom_config_file_flag(self):
        custom_ini = self.tmp_path / "my_custom.ini"
        res_set = self._run("--config-file", str(custom_ini), "--set-db", str(self.db_path))
        self.assertEqual(res_set.returncode, 0, res_set.stderr)
        self.assertTrue(custom_ini.is_file())
        self.assertFalse((self.tmp_path / ".config" / "strava-visualizer").exists())

        res_sum = self._run("--config-file", str(custom_ini), "--summary")
        self.assertEqual(res_sum.returncode, 0, res_sum.stderr)
        self.assertIn("Total Activities: 12", res_sum.stdout)

    def test_year_without_monthly_or_all_warns(self):
        res = self._run(str(self.db_path), "--summary", "--year", "2024")
        self.assertEqual(res.returncode, 0)
        self.assertIn("Warning: --year only applies to --monthly or --all", res.stderr)

    def test_config_and_viz_combo_warns_and_runs_set_db_before_config(self):
        res = self._run("--set-db", str(self.db_path), "--config", "--summary")
        self.assertEqual(res.returncode, 0)
        self.assertIn(f"path = {self.db_path.resolve()}", res.stdout)
        self.assertIn("Warning: Visualization options are ignored", res.stderr)

    def test_no_db_error_uses_prog_and_stderr(self):
        res = self._run("--summary")
        self.assertEqual(res.returncode, 1)
        self.assertEqual(res.stdout, "")
        self.assertIn("No database path specified", res.stderr)
        self.assertIn("python -m strava_visualizer", res.stderr)
        self.assertNotIn("__main__.py", res.stderr)
        self.assertNotIn("strava_visualizer.py", res.stderr)

    def test_set_db_rejects_directory_and_resolves_relative_path(self):
        bad = self._run("--set-db", str(self.tmp_path))
        self.assertEqual(bad.returncode, 1)
        self.assertIn("not a file", bad.stderr)

        good = self._run("--set-db", "strava.db", cwd=self.tmp_path)
        self.assertEqual(good.returncode, 0, good.stderr)
        cfg = StravaConfig(config_dir=str(self.tmp_path / ".config" / "strava-visualizer"))
        self.assertEqual(cfg.get_db_path(), str(self.db_path.resolve()))


if __name__ == "__main__":
    unittest.main()
