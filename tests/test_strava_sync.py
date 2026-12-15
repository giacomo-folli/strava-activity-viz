"""Tests for Strava OAuth2 credentials, schema bootstrap, sync engine, and --sync CLI."""

from __future__ import annotations

import contextlib
from datetime import datetime, timezone
import io
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.request import urlopen
import zipfile

import requests
from stravalib import exc as strava_exc
from stravalib import model as strava_model

from strava_visualizer.cli.argument_parser import create_argument_parser
from strava_visualizer.cli.main import handle_sync_command, main
from strava_visualizer.config.config_manager import StravaConfig
from strava_visualizer.database.queries import get_activity_summary, get_gear_stats
from strava_visualizer.database.schema import ensure_database_schema, resolve_default_db_file
from strava_visualizer.strava.auth import (
    StravaAuthError,
    StravaCredentials,
    credentials_path_for_config,
    extract_code_from_input,
    get_authenticated_client,
    load_credentials,
    run_interactive_oauth,
    save_credentials,
)
from strava_visualizer.strava.importer import StravaImportError, import_strava_export
from strava_visualizer.strava.sync import (
    get_latest_activity_date,
    serialize_activity,
    sync_strava,
)
from strava_visualizer.utils.colors import Colors


def _make_activity(
    activity_id: int,
    name: str,
    start_date: str,
    distance: float = 10000.0,
    gear_id: str | None = "b1",
    activity_type: str = "Ride",
    sport_type: str = "GravelRide",
) -> strava_model.SummaryActivity:
    return strava_model.SummaryActivity(
        id=activity_id,
        upload_id=activity_id * 100,
        name=name,
        start_date=start_date,
        moving_time=1800,
        elapsed_time=1900,
        distance=distance,
        total_elevation_gain=125.0,
        gear_id=gear_id,
        type=activity_type,
        sport_type=sport_type,
        commute=False,
        trainer=False,
        start_latlng=[45.0, 10.0],
    )


class _FakeStravaClient:
    def __init__(
        self,
        *,
        athlete: object | None = None,
        activities: list | None = None,
        fail_after: int | None = None,
        fail_exc: Exception | None = None,
        exchange_tokens: dict | None = None,
        refresh_tokens: dict | None = None,
    ):
        self.athlete = athlete or SimpleNamespace(
            bikes=[SimpleNamespace(id="b1", name="Canyon Grail")],
            shoes=[SimpleNamespace(id="g1", name="Pegasus 41")],
        )
        self.activities = activities if activities is not None else []
        self.fail_after = fail_after
        self.fail_exc = fail_exc
        self.exchange_tokens = exchange_tokens or {
            "access_token": "acc_new",
            "refresh_token": "ref_new",
            "expires_at": int(time.time()) + 7200,
        }
        self.refresh_tokens = refresh_tokens or {
            "access_token": "acc_refreshed",
            "refresh_token": "ref_refreshed",
            "expires_at": int(time.time()) + 7200,
        }
        self.last_after = "UNSET"
        self.refresh_called = False
        self.exchanged_code: str | None = None

    def authorization_url(self, *, client_id, redirect_uri, scope, state):
        return f"https://www.strava.com/oauth/authorize?client_id={client_id}&redirect_uri={redirect_uri}&state={state}"

    def exchange_code_for_token(self, *, client_id, client_secret, code):
        self.exchanged_code = code
        return self.exchange_tokens

    def refresh_access_token(self, *, client_id, client_secret, refresh_token):
        self.refresh_called = True
        return self.refresh_tokens

    def get_athlete(self):
        return self.athlete

    def get_activities(self, *, after=None):
        self.last_after = after
        for idx, act in enumerate(self.activities):
            if self.fail_after is not None and idx >= self.fail_after:
                raise self.fail_exc or strava_exc.RateLimitExceeded("429 Too Many Requests")
            yield act


class TestStravaAuth(unittest.TestCase):
    def setUp(self):
        Colors.set_enabled(False)
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmpdir.name)
        self.config = StravaConfig(config_dir=str(self.tmp_path / "cfg"))

    def tearDown(self):
        self.tmpdir.cleanup()
        Colors.set_enabled(True)

    def test_save_and_load_credentials_with_0600_permissions(self):
        creds_path = credentials_path_for_config(self.config)
        creds = StravaCredentials(
            client_id=12345,
            client_secret="super-secret",
            access_token="tok-1",
            refresh_token="ref-1",
            expires_at=int(time.time()) + 3600,
        )
        save_credentials(creds_path, creds)

        if os.name == "posix":
            mode = stat.S_IMODE(creds_path.stat().st_mode)
            self.assertEqual(mode, 0o600)

        loaded = load_credentials(creds_path)
        self.assertEqual(loaded, creds)

        # Ensure config.ini never stores secrets
        ini_text = Path(self.config.config_file).read_text(encoding="utf-8")
        self.assertNotIn("super-secret", ini_text)
        self.assertNotIn("tok-1", ini_text)

    def test_corrupt_credentials_raises_auth_error(self):
        creds_path = credentials_path_for_config(self.config)
        creds_path.write_text("{not-json", encoding="utf-8")
        with self.assertRaises(StravaAuthError):
            load_credentials(creds_path)

    def test_extract_code_from_url_and_bare_code(self):
        self.assertEqual(extract_code_from_input("abc123"), "abc123")
        self.assertEqual(
            extract_code_from_input("http://localhost:8000/callback?state=xyz&code=code_999&scope=read"),
            "code_999",
        )
        with self.assertRaises(StravaAuthError):
            extract_code_from_input("http://localhost:8000/callback?error=access_denied")
        with self.assertRaises(StravaAuthError):
            extract_code_from_input("http://localhost:8000/callback?state=xyz")

    def test_get_authenticated_client_refreshes_expired_token(self):
        creds_path = credentials_path_for_config(self.config)
        expired = StravaCredentials(
            client_id=42,
            client_secret="sec",
            access_token="old_tok",
            refresh_token="old_ref",
            expires_at=int(time.time()) - 10,
        )
        save_credentials(creds_path, expired)

        fake = _FakeStravaClient()
        _, updated = get_authenticated_client(self.config, client_factory=lambda **_: fake)
        self.assertTrue(fake.refresh_called)
        self.assertEqual(updated.access_token, "acc_refreshed")
        self.assertEqual(load_credentials(creds_path).access_token, "acc_refreshed")

    def test_interactive_oauth_localhost_callback(self):
        creds_path = credentials_path_for_config(self.config)
        fake = _FakeStravaClient()

        def _fake_browser_open(url: str) -> bool:
            # Parse redirect_uri and state from auth_url and hit the live local callback server
            from urllib.parse import parse_qs, urlparse

            qs = parse_qs(urlparse(url).query)
            redirect_uri = qs["redirect_uri"][0]
            state = qs["state"][0]
            callback_url = f"{redirect_uri}?state={state}&code=live_cb_code"

            def _hit():
                time.sleep(0.05)
                with urlopen(callback_url, timeout=5) as resp:
                    resp.read()

            threading.Thread(target=_hit, daemon=True).start()
            return True

        env = {"STRAVA_CLIENT_ID": "101", "STRAVA_CLIENT_SECRET": "my-secret"}
        with patch.dict(os.environ, env), patch("webbrowser.open", side_effect=_fake_browser_open):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                creds = run_interactive_oauth(creds_path, client_factory=lambda **_: fake)

        self.assertEqual(fake.exchanged_code, "live_cb_code")
        self.assertEqual(creds.access_token, "acc_new")
        self.assertTrue(creds_path.is_file())

    def test_interactive_oauth_manual_fallback_when_browser_unavailable(self):
        creds_path = credentials_path_for_config(self.config)
        fake = _FakeStravaClient()
        env = {"STRAVA_CLIENT_ID": "101", "STRAVA_CLIENT_SECRET": "my-secret"}

        with (
            patch.dict(os.environ, env),
            patch("webbrowser.open", return_value=False),
            patch("builtins.input", return_value="http://localhost:8000/callback?code=pasted_code"),
        ):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                creds = run_interactive_oauth(creds_path, client_factory=lambda **_: fake)

        self.assertEqual(fake.exchanged_code, "pasted_code")
        self.assertEqual(creds.access_token, "acc_new")


class TestStravaSync(unittest.TestCase):
    def setUp(self):
        Colors.set_enabled(False)
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmpdir.name)
        self.db_path = self.tmp_path / "strava.db"

    def tearDown(self):
        self.tmpdir.cleanup()
        Colors.set_enabled(True)

    def test_resolve_default_db_file_respects_xdg_data_home(self):
        xdg_data = self.tmp_path / "data"
        with patch.dict(os.environ, {"XDG_DATA_HOME": str(xdg_data)}):
            self.assertEqual(
                Path(resolve_default_db_file()),
                xdg_data / "strava-visualizer" / "strava.db",
            )

    def test_serialize_real_stravalib_summary_activity(self):
        act = _make_activity(7, "Gravel Loop", "2024-05-01T08:00:00Z", distance=42195.0)
        row = serialize_activity(act)
        self.assertEqual(row["id"], 7)
        self.assertEqual(row["type"], "Ride")
        self.assertEqual(row["sport_type"], "GravelRide")
        self.assertEqual(row["start_date"], "2024-05-01T08:00:00Z")
        self.assertEqual(row["distance"], 42195.0)
        self.assertTrue(row["has_location_data"])
        self.assertIn("Gravel Loop", row["json"])

    def test_incremental_sync_and_full_sync_upsert(self):
        conn = ensure_database_schema(self.db_path)
        try:
            # First sync (empty DB -> after=None)
            client1 = _FakeStravaClient(
                activities=[
                    _make_activity(1, "Morning Ride", "2024-05-01T08:00:00Z", distance=20000.0, gear_id="b1"),
                    _make_activity(2, "Evening Run", "2024-05-02T18:00:00Z", distance=8000.0, gear_id="g1", activity_type="Run", sport_type="Run"),
                ]
            )
            res1 = sync_strava(conn, client1, full_sync=False)
            self.assertFalse(res1.interrupted)
            self.assertEqual(res1.activities_synced, 2)
            self.assertEqual(res1.gear_synced, 2)
            self.assertIsNone(client1.last_after)

            # Verify both bikes and shoes show up in gear_stats!
            gear = get_gear_stats(conn)
            gear_names = {g["gear_name"] for g in gear}
            self.assertEqual(gear_names, {"Canyon Grail", "Pegasus 41"})

            # Second incremental sync -> passes latest start_date as `after`
            client2 = _FakeStravaClient(
                activities=[
                    _make_activity(3, "New Ride", "2024-05-05T09:00:00Z", distance=30000.0, gear_id="b1"),
                ]
            )
            res2 = sync_strava(conn, client2, full_sync=False)
            self.assertEqual(res2.activities_synced, 1)
            self.assertEqual(client2.last_after, datetime(2024, 5, 2, 18, 0, tzinfo=timezone.utc))
            self.assertEqual(get_activity_summary(conn)["total_activities"], 3)

            # Full sync -> passes after=None and updates renamed activity via UPSERT
            client3 = _FakeStravaClient(
                activities=[
                    _make_activity(1, "Renamed Morning Ride", "2024-05-01T08:00:00Z", distance=20000.0, gear_id="b1"),
                ]
            )
            res3 = sync_strava(conn, client3, full_sync=True)
            self.assertIsNone(client3.last_after)
            self.assertEqual(res3.activities_synced, 1)
            name = conn.execute("SELECT name FROM activity WHERE id = 1").fetchone()["name"]
            self.assertEqual(name, "Renamed Morning Ride")
            self.assertEqual(get_latest_activity_date(conn), datetime(2024, 5, 5, 9, 0, tzinfo=timezone.utc))
        finally:
            conn.close()

    def test_rate_limit_and_network_error_preserve_committed_batches(self):
        conn = ensure_database_schema(self.db_path)
        try:
            activities = [
                _make_activity(i, f"Act {i}", f"2024-06-{i:02d}T08:00:00Z")
                for i in range(1, 6)
            ]
            # Fail on 4th activity with batch_size=2 -> 2 committed in batch 1 + 1 flushed on error = 3 saved
            client = _FakeStravaClient(
                activities=activities,
                fail_after=3,
                fail_exc=strava_exc.RateLimitExceeded("429 limit reached"),
            )
            res = sync_strava(conn, client, batch_size=2)
            self.assertTrue(res.interrupted)
            self.assertEqual(res.activities_synced, 3)
            self.assertIn("rate limit", res.error_message.lower())
            self.assertEqual(get_activity_summary(conn)["total_activities"], 3)

            # Network error also commits partial progress cleanly
            net_client = _FakeStravaClient(
                activities=activities[3:],
                fail_after=1,
                fail_exc=requests.ConnectionError("offline"),
            )
            res_net = sync_strava(conn, net_client, batch_size=2)
            self.assertTrue(res_net.interrupted)
            self.assertEqual(res_net.activities_synced, 1)
            self.assertEqual(get_activity_summary(conn)["total_activities"], 4)
        finally:
            conn.close()

    def test_application_inactive_points_to_import_export(self):
        conn = ensure_database_schema(self.db_path)
        try:
            class _InactiveClient(_FakeStravaClient):
                def get_athlete(self):
                    raise strava_exc.ApplicationInactive("Application Inactive")

            res = sync_strava(conn, _InactiveClient())
            self.assertTrue(res.interrupted)
            self.assertIn("--import-export", res.error_message)
            self.assertIn("subscription", res.error_message.lower())
        finally:
            conn.close()

    def test_cli_sync_auto_creates_default_db_and_supports_chained_visualizations(self):
        xdg_cfg = self.tmp_path / "xdg_cfg"
        xdg_data = self.tmp_path / "xdg_data"
        fake = _FakeStravaClient(
            activities=[_make_activity(10, "Synced Ride", "2024-09-01T07:00:00Z", distance=25000.0)]
        )
        dummy_creds = StravaCredentials(1, "s", "a", "r", int(time.time()) + 3600)

        env = {"XDG_CONFIG_HOME": str(xdg_cfg), "XDG_DATA_HOME": str(xdg_data)}
        with (
            patch.dict(os.environ, env),
            patch("strava_visualizer.cli.main.get_authenticated_client", return_value=(fake, dummy_creds)),
        ):
            # 1) --sync alone: auto-creates DB, saves to config.ini, prints summary, does NOT render viz
            out = io.StringIO()
            with patch("sys.argv", ["strava-visualizer", "--sync"]), contextlib.redirect_stdout(out):
                main()
            text = out.getvalue()
            self.assertIn("Sync complete: 1 activities and 2 gear items synced.", text)
            self.assertNotIn("STRAVA ACTIVITIES SUMMARY", text)

            expected_db = xdg_data / "strava-visualizer" / "strava.db"
            self.assertTrue(expected_db.is_file())
            cfg = StravaConfig(config_file=str(xdg_cfg / "strava-visualizer" / "config.ini"))
            self.assertEqual(Path(cfg.get_db_path()), expected_db.resolve())

            # 2) --sync --summary: syncs then renders summary
            out2 = io.StringIO()
            with patch("sys.argv", ["strava-visualizer", "--sync", "--summary"]), contextlib.redirect_stdout(out2):
                main()
            text2 = out2.getvalue()
            self.assertIn("Sync complete:", text2)
            self.assertIn("STRAVA ACTIVITIES SUMMARY", text2)
            self.assertIn("Total Activities: 1", text2)


class TestStravaExportImport(unittest.TestCase):
    def setUp(self):
        Colors.set_enabled(False)
        self.tmpdir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.tmpdir.name)
        self.db_path = self.tmp_path / "imported.db"

    def tearDown(self):
        self.tmpdir.cleanup()
        Colors.set_enabled(True)

    def _sample_csv_text(self) -> str:
        # Mirrors real Strava bulk export including duplicate Elapsed Time, Distance (km + m), and Commute columns
        return (
            "Activity ID,Activity Date,Activity Name,Activity Type,Activity Description,"
            "Elapsed Time,Distance,Commute,Activity Gear,Filename,"
            "Elapsed Time,Moving Time,Distance,Elevation Gain,Commute,Trainer\n"
            '1001,"Jan 15, 2024, 8:30:00 AM",Morning Climb,Ride,,5500,45.23,false,Canyon Grail,activities/1001.fit.gz,5500,5400,45230.0,820.5,0.0,false\n'
            '1002,"Feb 2, 2024, 6:15:00 PM",Commute Home,Run,,1900,8.50,true,Pegasus 41,,1900,1800,8500.0,45.0,1.0,false\n'
            'bad_id,"Feb 3, 2024, 7:00:00 AM",Corrupt Row,Run,,100,1.0,false,,,100,100,1000.0,0,0.0,false\n'
        )

    def test_import_csv_handles_duplicate_strava_columns_and_gear(self):
        csv_path = self.tmp_path / "activities.csv"
        csv_path.write_text(self._sample_csv_text(), encoding="utf-8")

        conn = ensure_database_schema(self.db_path)
        try:
            res = import_strava_export(csv_path, conn)
            self.assertEqual(res.activities_imported, 2)
            self.assertEqual(res.gear_imported, 2)
            self.assertEqual(res.rows_skipped, 1)

            summary = get_activity_summary(conn)
            self.assertEqual(summary["total_activities"], 2)
            # 45,230m + 8,500m = 53,730m (uses the meters column, NOT 45.23 + 8.50!)
            self.assertAlmostEqual(summary["total_distance"], 53730.0)
            self.assertEqual(summary["total_moving_time"], 7200)

            row1 = conn.execute("SELECT * FROM activity WHERE id = 1001").fetchone()
            self.assertEqual(row1["start_date"], "2024-01-15T08:30:00Z")
            self.assertEqual(row1["commute"], 0)
            self.assertEqual(row1["has_location_data"], 1)

            row2 = conn.execute("SELECT * FROM activity WHERE id = 1002").fetchone()
            self.assertEqual(row2["commute"], 1)
            self.assertEqual(row2["has_location_data"], 0)

            gear_names = {g["gear_name"] for g in get_gear_stats(conn)}
            self.assertEqual(gear_names, {"Canyon Grail", "Pegasus 41"})
        finally:
            conn.close()

    def test_import_zip_archive_and_cli_chaining(self):
        zip_path = self.tmp_path / "export_999.zip"
        with zipfile.ZipFile(zip_path, "w") as zf:
            zf.writestr("export_999/activities.csv", self._sample_csv_text())

        xdg_cfg = self.tmp_path / "xdg_cfg"
        xdg_data = self.tmp_path / "xdg_data"
        env = {"XDG_CONFIG_HOME": str(xdg_cfg), "XDG_DATA_HOME": str(xdg_data)}

        with patch.dict(os.environ, env):
            out = io.StringIO()
            with (
                patch("sys.argv", ["strava-visualizer", "--import-export", str(zip_path), "--summary"]),
                contextlib.redirect_stdout(out),
            ):
                main()

        text = out.getvalue()
        self.assertIn("Import complete: 2 activities and 2 gear items imported (1 invalid rows skipped).", text)
        self.assertIn("STRAVA ACTIVITIES SUMMARY", text)
        self.assertIn("Total Distance: 53.73 km", text)

    def test_import_errors_on_missing_activities_csv_in_zip(self):
        bad_zip = self.tmp_path / "empty_export.zip"
        with zipfile.ZipFile(bad_zip, "w") as zf:
            zf.writestr("profile.csv", "id,name\n1,Test\n")

        conn = ensure_database_schema(self.db_path)
        try:
            with self.assertRaises(StravaImportError):
                import_strava_export(bad_zip, conn)
        finally:
            conn.close()

    def test_import_italian_localized_csv_with_curly_apostrophes_and_dates(self):
        csv_text = (
            "ID attività,Data dell’attività,Nome attività,Tipo attività,Descrizione dell’attività,"
            "Tempo trascorso,Distanza,Frequenza cardiaca massima,Sforzo relativo,Tragitto pendolare,"
            "Nota privata sulle attività,Attrezzatura attività,Nome del file,Peso dell’atleta,Peso della bici,"
            "Tempo trascorso,Tempo in movimento,Distanza,Dislivello positivo,Tragitto pendolare,Bicicletta\n"
            '21105084419,"24 ott 2026, 09:28:52",Corsa mattutina,Corsa,,2525,"5,41",,,false,,ASICS GT-2000,activities/21105084419.gpx,,,2525.0,2149.0,5418.6,44.9,0.0,\n'
            '20794219609,"11 gen 2025, 14:56:57",Pedalata,Ciclismo,,7202,"28,15",,,true,,Btwin Rockrider 520,activities/20794219609.fit,,,7202.0,6619.0,28156.1,329.6,1.0,17073819.0\n'
            '20755055546,"15 ago 2025, 08:11:11",Giro estivo,Corsa,,3000,"6,91",,,false,,,,,,3000.0,2900.0,,120.5,0.0,\n'
        )
        csv_path = self.tmp_path / "activities_it.csv"
        csv_path.write_text(csv_text, encoding="utf-8")

        conn = ensure_database_schema(self.db_path)
        try:
            res = import_strava_export(csv_path, conn)
            self.assertEqual(res.activities_imported, 3)
            self.assertEqual(res.gear_imported, 2)
            self.assertEqual(res.rows_skipped, 0)

            row1 = conn.execute("SELECT * FROM activity WHERE id = 21105084419").fetchone()
            self.assertEqual(row1["start_date"], "2026-10-24T09:28:52Z")
            self.assertEqual(row1["type"], "Corsa")
            self.assertAlmostEqual(row1["distance"], 5418.6)
            self.assertEqual(row1["moving_time"], 2149)
            self.assertAlmostEqual(row1["total_elevation_gain"], 44.9)
            self.assertEqual(row1["commute"], 0)
            self.assertEqual(row1["has_location_data"], 1)

            row2 = conn.execute("SELECT * FROM activity WHERE id = 20794219609").fetchone()
            self.assertEqual(row2["start_date"], "2025-01-11T14:56:57Z")
            self.assertEqual(row2["commute"], 1)
            self.assertEqual(row2["gear_id"], "17073819.0")

            # Row 3 has empty raw meters column -> falls back to km column ("6,91" * 1000 = 6910.0)
            row3 = conn.execute("SELECT * FROM activity WHERE id = 20755055546").fetchone()
            self.assertEqual(row3["start_date"], "2025-08-15T08:11:11Z")
            self.assertAlmostEqual(row3["distance"], 6910.0)
        finally:
            conn.close()

    def test_import_other_localized_headers_and_dates(self):
        # French headers & dates + German/Spanish/CJK date formats
        csv_text = (
            "ID de l’activité,Date de l’activité,Nom de l’activité,Type d’activité,"
            "Temps écoulé,Distance,Durée de déplacement,Distance,Dénivelé positif,Déplacement\n"
            '3001,"15 févr. 2024 à 08:30:00",Sortie vélo,Vélo,3600,"12,50",3500,12500.0,"1.234,5",non\n'
            '3002,"5. Okt. 2024, 17:45:00",Abendlauf,Lauf,1800,"5,00",1750,5000.0,85.0,ja\n'
            '3003,"12 de ene. de 2025, 8:15:00 a.m.",Carrera,Carrera,1200,"3,20",1150,3200.0,20.0,no\n'
            '3004,"2025年3月9日 07:05:10",朝ラン,ラン,2000,"6,00",1950,6000.0,30.0,false\n'
        )
        csv_path = self.tmp_path / "activities_multi.csv"
        csv_path.write_text(csv_text, encoding="utf-8")

        conn = ensure_database_schema(self.db_path)
        try:
            res = import_strava_export(csv_path, conn)
            self.assertEqual(res.activities_imported, 4)

            rows = {
                r["id"]: r
                for r in conn.execute("SELECT id, start_date, total_elevation_gain, commute FROM activity").fetchall()
            }
            self.assertEqual(rows[3001]["start_date"], "2024-02-15T08:30:00Z")
            self.assertAlmostEqual(rows[3001]["total_elevation_gain"], 1234.5)
            self.assertEqual(rows[3001]["commute"], 0)
            self.assertEqual(rows[3002]["start_date"], "2024-10-05T17:45:00Z")
            self.assertEqual(rows[3002]["commute"], 1)
            self.assertEqual(rows[3003]["start_date"], "2025-01-12T08:15:00Z")
            self.assertEqual(rows[3004]["start_date"], "2025-03-09T07:05:10Z")
        finally:
            conn.close()

    def test_import_unrecognized_locale_falls_back_to_official_strava_layout(self):
        # Unknown language headers matching Strava's official 21+ column layout
        # (duplicate Elapsed Time at 5 & 15 and duplicate Distance at 6 & 17)
        headers = [
            "X_ID", "X_Date", "X_Name", "X_Type", "X_Desc",
            "X_Elapsed", "X_Dist", "X_MaxHR", "X_RelEff", "X_Commute",
            "X_Note", "X_GearName", "X_File", "X_AthW", "X_BikeW",
            "X_Elapsed", "X_Moving", "X_Dist", "X_MaxSpd", "X_AvgSpd",
            "X_ElevGain",
        ]
        row = [
            "4001", "2025-04-01 10:00:00", "Morning Run", "Run", "",
            "1800", "5.0", "", "", "false",
            "", "Trail Shoes", "activities/4001.gpx", "", "",
            "1800.0", "1750.0", "5012.3", "", "",
            "95.0",
        ]
        export_dir = self.tmp_path / "extracted_export"
        export_dir.mkdir()
        (export_dir / "activities.csv").write_text(
            ",".join(headers) + "\n" + ",".join(row) + "\n",
            encoding="utf-8",
        )

        conn = ensure_database_schema(self.db_path)
        try:
            # Also exercises importing directly from an extracted export directory
            res = import_strava_export(export_dir, conn)
            self.assertEqual(res.activities_imported, 1)
            self.assertEqual(res.gear_imported, 1)
            saved = conn.execute("SELECT * FROM activity WHERE id = 4001").fetchone()
            self.assertAlmostEqual(saved["distance"], 5012.3)
            self.assertEqual(saved["moving_time"], 1750)
            self.assertAlmostEqual(saved["total_elevation_gain"], 95.0)
        finally:
            conn.close()

    def test_import_rejects_arbitrary_non_strava_csv(self):
        bad_csv = self.tmp_path / "random.csv"
        bad_csv.write_text("id,name,value\n1,foo,42\n", encoding="utf-8")

        conn = ensure_database_schema(self.db_path)
        try:
            with self.assertRaises(StravaImportError):
                import_strava_export(bad_csv, conn)
        finally:
            conn.close()


if __name__ == "__main__":
    unittest.main()
