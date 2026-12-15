"""Tests for formatting utilities and terminal color configuration."""

import os
import unittest
from unittest.mock import patch

from strava_visualizer.utils.colors import Colors
from strava_visualizer.utils.formatters import (
    create_bar_chart,
    format_date,
    format_distance,
    format_duration,
    format_elevation,
    truncate_text,
)


class _FakeStream:
    def __init__(self, tty):
        self._tty = tty

    def isatty(self):
        return self._tty


class TestFormatters(unittest.TestCase):
    def test_format_duration_integers_and_floats(self):
        self.assertEqual(format_duration(None), "N/A")
        self.assertEqual(format_duration(0), "0s")
        self.assertEqual(format_duration(45), "45s")
        self.assertEqual(format_duration(125), "2m 5s")
        self.assertEqual(format_duration(3661), "1h 1m 1s")
        # Floats from SQLite AVG(moving_time) must round cleanly
        self.assertEqual(format_duration(2272.3456789), "37m 52s")
        self.assertEqual(format_duration(3661.6), "1h 1m 2s")
        self.assertEqual(format_duration(-65), "-1m 5s")

    def test_format_distance(self):
        self.assertEqual(format_distance(None), "N/A")
        self.assertEqual(format_distance(0), "0 m")
        self.assertEqual(format_distance(500), "500 m")
        self.assertEqual(format_distance(1000), "1.00 km")
        self.assertEqual(format_distance(12345.6), "12.35 km")
        self.assertEqual(format_distance(2847320), "2,847.32 km")

    def test_format_elevation(self):
        self.assertEqual(format_elevation(None), "N/A")
        self.assertEqual(format_elevation(0), "0 m")
        self.assertEqual(format_elevation(456.7), "457 m")
        self.assertEqual(format_elevation(28456), "28,456 m")

    def test_truncate_text(self):
        self.assertEqual(truncate_text("Short", 10), "Short")
        self.assertEqual(truncate_text("A very long activity title indeed", 15), "A very long ...")
        self.assertEqual(truncate_text("abcdef", 3), "abc")
        self.assertEqual(truncate_text("abcdef", 0), "")

    def test_format_date(self):
        self.assertEqual(format_date(None), "N/A")
        self.assertEqual(format_date(""), "N/A")
        self.assertEqual(format_date("2024-01-15T08:30:00Z"), "2024-01-15")
        self.assertEqual(format_date("2024-01-15T08:30:00Z", "%d/%m/%Y"), "15/01/2024")
        self.assertEqual(format_date("2024-01-15 08:30:00", "%b %d, %Y"), "Jan 15, 2024")
        self.assertEqual(format_date("2024-01-15", "%Y/%m/%d"), "2024/01/15")
        self.assertEqual(format_date("not-a-date", "%d/%m/%Y"), "not-a-date")

    def test_create_bar_chart_formats_floats_and_handles_edge_cases(self):
        self.assertEqual(create_bar_chart({}), [])
        lines = create_bar_chart({"Ride": 2847.3200000000006}, max_width=10)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].endswith(" 2847.32"))

        int_lines = create_bar_chart({"Ride": 10, "Run": 5}, max_width=10)
        self.assertTrue(int_lines[0].endswith(" 10"))
        self.assertTrue(int_lines[1].endswith(" 5"))

        none_lines = create_bar_chart({None: None}, max_width=10)
        self.assertIn("Unknown", none_lines[0])
        self.assertTrue(none_lines[0].endswith(" N/A"))

        # Long labels dynamically widen column so bars still align
        aligned = create_bar_chart({"HighIntensityIntervalTraining": 10, "Run": 5}, max_width=10)
        self.assertEqual(aligned[0].index("█"), aligned[1].index("█"))


class TestColors(unittest.TestCase):
    def tearDown(self):
        Colors.set_enabled(True)

    def test_configure_respects_tty_and_use_colors(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("NO_COLOR", None)
            Colors.configure(use_colors=True, stream=_FakeStream(tty=True))
            self.assertNotEqual(Colors.HEADER, "")

            Colors.configure(use_colors=False, stream=_FakeStream(tty=True))
            self.assertEqual(Colors.HEADER, "")
            self.assertEqual(Colors.ENDC, "")

            Colors.configure(use_colors=True, stream=_FakeStream(tty=False))
            self.assertEqual(Colors.HEADER, "")

    def test_configure_respects_no_color_env(self):
        with patch.dict(os.environ, {"NO_COLOR": "1"}):
            Colors.configure(use_colors=True, stream=_FakeStream(tty=True))
            self.assertEqual(Colors.HEADER, "")


if __name__ == "__main__":
    unittest.main()
