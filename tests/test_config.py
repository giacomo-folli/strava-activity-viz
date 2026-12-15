"""Tests for StravaConfig management and resilience."""

import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from strava_visualizer.config.config_manager import StravaConfig
from strava_visualizer.utils.colors import Colors


def _capture(fn, *args, **kwargs):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        res = fn(*args, **kwargs)
    return res, out.getvalue(), err.getvalue()


class TestStravaConfig(unittest.TestCase):
    def setUp(self):
        Colors.set_enabled(False)
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmpdir.name)

    def tearDown(self):
        self.tmpdir.cleanup()
        Colors.set_enabled(True)

    def test_creates_default_config(self):
        cfg = StravaConfig(config_dir=str(self.tmp_path / "cfg"))
        self.assertTrue((self.tmp_path / "cfg" / "config.ini").is_file())
        self.assertEqual(cfg.get_chart_width(), 50)
        self.assertEqual(cfg.get_recent_limit(), 10)
        self.assertEqual(cfg.get_min_distance(), 0.0)
        self.assertIsNone(cfg.get_default_year())
        self.assertEqual(cfg.get_date_format(), "%Y-%m-%d")
        self.assertTrue(cfg.use_colors())

    def test_set_db_path_creates_missing_database_section(self):
        cfg_dir = self.tmp_path / "nosec"
        cfg_dir.mkdir()
        (cfg_dir / "config.ini").write_text("[Display]\nuse_colors = false\n", encoding="utf-8")

        cfg = StravaConfig(config_dir=str(cfg_dir))
        cfg.set_db_path("/tmp/example.db")
        self.assertEqual(cfg.get_db_path(), "/tmp/example.db")
        self.assertFalse(cfg.use_colors())

    def test_invalid_numeric_values_fallback_with_warning(self):
        cfg_dir = self.tmp_path / "badvals"
        cfg_dir.mkdir()
        (cfg_dir / "config.ini").write_text(
            "[Display]\nmax_chart_width = abc\ndefault_recent_limit = -5\n"
            "[Filters]\nmin_distance = nope\ndefault_year = xyz\n",
            encoding="utf-8",
        )
        cfg = StravaConfig(config_dir=str(cfg_dir))

        width, _, err = _capture(cfg.get_chart_width)
        self.assertEqual(width, 50)
        self.assertIn("Warning", err)

        limit, _, err = _capture(cfg.get_recent_limit)
        self.assertEqual(limit, 10)
        self.assertIn("Warning", err)

        min_dist, _, err = _capture(cfg.get_min_distance)
        self.assertEqual(min_dist, 0.0)
        self.assertIn("Warning", err)

        year, _, err = _capture(cfg.get_default_year)
        self.assertIsNone(year)
        self.assertIn("Warning", err)

    def test_corrupt_ini_exits_cleanly(self):
        cfg_dir = self.tmp_path / "corrupt"
        cfg_dir.mkdir()
        (cfg_dir / "config.ini").write_text("missing section header\nkey = val\n", encoding="utf-8")

        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            with self.assertRaises(SystemExit) as ctx:
                StravaConfig(config_dir=str(cfg_dir))
        self.assertEqual(ctx.exception.code, 1)
        self.assertIn("Failed to parse config file", err.getvalue())

    def test_edit_config_prevents_shell_injection_and_checks_status(self):
        cfg = StravaConfig(config_dir=str(self.tmp_path / "editor"))

        with patch.dict(os.environ, {"EDITOR": "true; echo INJECTED"}):
            ok, out, err = _capture(cfg.edit_config)
            self.assertFalse(ok)
            self.assertNotIn("INJECTED", out)
            self.assertNotIn("INJECTED", err)

        with patch.dict(os.environ, {"EDITOR": "nonexistent_editor_xyz_999"}):
            ok, _, err = _capture(cfg.edit_config)
            self.assertFalse(ok)
            self.assertIn("not found", err)

        with patch.dict(os.environ, {"EDITOR": "false"}):
            ok, _, err = _capture(cfg.edit_config)
            self.assertFalse(ok)
            self.assertIn("exited with status", err)

        with patch.dict(os.environ, {"EDITOR": "true"}):
            ok, _, _ = _capture(cfg.edit_config)
            self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main()
