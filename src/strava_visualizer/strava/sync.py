"""Incremental and full Strava activity/gear synchronization into SQLite."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import sqlite3
from typing import Any, Iterable

import requests
from stravalib import exc as strava_exc

SYNC_BATCH_SIZE = 50

_UPSERT_BIKE_SQL = """
INSERT INTO bike (id, name, json)
VALUES (:id, :name, :json)
ON CONFLICT(id) DO UPDATE SET
    name = excluded.name,
    json = excluded.json
"""

_UPSERT_ACTIVITY_SQL = """
INSERT INTO activity (
    id, upload_id, name, start_date, moving_time, elapsed_time,
    distance, total_elevation_gain, gear_id, type, sport_type,
    commute, trainer, has_location_data, json
) VALUES (
    :id, :upload_id, :name, :start_date, :moving_time, :elapsed_time,
    :distance, :total_elevation_gain, :gear_id, :type, :sport_type,
    :commute, :trainer, :has_location_data, :json
)
ON CONFLICT(id) DO UPDATE SET
    upload_id = excluded.upload_id,
    name = excluded.name,
    start_date = excluded.start_date,
    moving_time = excluded.moving_time,
    elapsed_time = excluded.elapsed_time,
    distance = excluded.distance,
    total_elevation_gain = excluded.total_elevation_gain,
    gear_id = excluded.gear_id,
    type = excluded.type,
    sport_type = excluded.sport_type,
    commute = excluded.commute,
    trainer = excluded.trainer,
    has_location_data = excluded.has_location_data,
    json = excluded.json
"""


@dataclass
class SyncResult:
    """Summary of a completed or partially interrupted Strava sync run."""

    activities_synced: int = 0
    gear_synced: int = 0
    interrupted: bool = False
    error_message: str | None = None


def _unwrap_model_value(value: Any) -> Any:
    """Unwrap stravalib Pydantic RootModels (e.g. RelaxedActivityType, LatLon)."""
    return getattr(value, "root", value)


def _serialize_raw_json(obj: Any) -> str:
    """Serialize a stravalib Pydantic model or plain object to JSON text."""
    if hasattr(obj, "model_dump_json"):
        return str(obj.model_dump_json())
    if hasattr(obj, "model_dump"):
        return json.dumps(obj.model_dump(), default=str)
    if isinstance(obj, dict):
        return json.dumps(obj, default=str)
    return json.dumps(vars(obj), default=str)


def _format_utc_iso(dt: Any) -> str | None:
    """Format a datetime (or ISO string) as UTC ISO-8601 'YYYY-MM-DDTHH:MM:SSZ'."""
    if dt is None:
        return None
    if isinstance(dt, datetime):
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    return str(dt)


def serialize_activity(activity: Any) -> dict[str, Any]:
    """Convert a stravalib SummaryActivity into a SQLite parameter dictionary."""
    raw_type = _unwrap_model_value(getattr(activity, "type", None))
    raw_sport_type = _unwrap_model_value(getattr(activity, "sport_type", None))
    raw_latlng = _unwrap_model_value(getattr(activity, "start_latlng", None))
    upload_id = getattr(activity, "upload_id", None)
    moving_time = getattr(activity, "moving_time", None)
    elapsed_time = getattr(activity, "elapsed_time", None)
    distance = getattr(activity, "distance", None)
    elevation = getattr(activity, "total_elevation_gain", None)
    commute = getattr(activity, "commute", None)
    trainer = getattr(activity, "trainer", None)

    return {
        "id": int(activity.id),
        "upload_id": str(upload_id) if upload_id is not None else None,
        "name": getattr(activity, "name", None),
        "start_date": _format_utc_iso(getattr(activity, "start_date", None)),
        "moving_time": int(moving_time) if moving_time is not None else None,
        "elapsed_time": int(elapsed_time) if elapsed_time is not None else None,
        "distance": float(distance) if distance is not None else None,
        "total_elevation_gain": float(elevation) if elevation is not None else None,
        "gear_id": getattr(activity, "gear_id", None),
        "type": str(raw_type) if raw_type is not None else None,
        "sport_type": str(raw_sport_type) if raw_sport_type is not None else None,
        "commute": bool(commute) if commute is not None else None,
        "trainer": bool(trainer) if trainer is not None else None,
        "has_location_data": bool(raw_latlng),
        "json": _serialize_raw_json(activity),
    }


def serialize_gear(gear: Any) -> dict[str, Any]:
    """Convert a stravalib SummaryGear (bike or shoe) into a SQLite row dict."""
    return {
        "id": str(gear.id),
        "name": getattr(gear, "name", None),
        "json": _serialize_raw_json(gear),
    }


def get_latest_activity_date(conn: sqlite3.Connection) -> datetime | None:
    """Return the newest start_date stored in the local activity table, or None."""
    row = conn.execute("SELECT MAX(start_date) AS max_date FROM activity").fetchone()
    if row is None or not row["max_date"]:
        return None

    raw = str(row["max_date"]).strip()
    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        return datetime.fromisoformat(normalized)
    except ValueError:
        return None


def upsert_gear(conn: sqlite3.Connection, gear_rows: Iterable[dict[str, Any]]) -> int:
    """Insert or update gear rows in the bike table and return the count written."""
    rows = list(gear_rows)
    if not rows:
        return 0
    conn.executemany(_UPSERT_BIKE_SQL, rows)
    conn.commit()
    return len(rows)


def upsert_activities(conn: sqlite3.Connection, activity_rows: Iterable[dict[str, Any]]) -> int:
    """Insert or update activity rows in the activity table and return the count written."""
    rows = list(activity_rows)
    if not rows:
        return 0
    conn.executemany(_UPSERT_ACTIVITY_SQL, rows)
    conn.commit()
    return len(rows)


def _sync_athlete_gear(client: Any, conn: sqlite3.Connection) -> int:
    """Fetch bikes and shoes from GET /athlete and upsert them into the bike table."""
    athlete = client.get_athlete()
    gear_items = list(getattr(athlete, "bikes", None) or []) + list(getattr(athlete, "shoes", None) or [])
    gear_rows = [serialize_gear(item) for item in gear_items if getattr(item, "id", None)]
    return upsert_gear(conn, gear_rows)


def sync_strava(
    conn: sqlite3.Connection,
    client: Any,
    *,
    full_sync: bool = False,
    batch_size: int = SYNC_BATCH_SIZE,
) -> SyncResult:
    """Sync gear and activities from Strava into SQLite, committing in batches.

    On rate limits (HTTP 429), network errors, or keyboard interruption, any
    already-fetched activities in the current batch are committed before returning
    a SyncResult with ``interrupted=True``.
    """
    result = SyncResult()
    batch: list[dict[str, Any]] = []

    def _flush_batch() -> None:
        if batch:
            result.activities_synced += upsert_activities(conn, batch)
            batch.clear()

    try:
        result.gear_synced = _sync_athlete_gear(client, conn)

        after = None if full_sync else get_latest_activity_date(conn)
        for activity in client.get_activities(after=after):
            batch.append(serialize_activity(activity))
            if len(batch) >= batch_size:
                _flush_batch()

        _flush_batch()
    except strava_exc.ApplicationInactive:
        _flush_batch()
        result.interrupted = True
        result.error_message = (
            "Strava rejected the request because your API application is inactive.\n"
            "Strava requires an active paid subscription on the account that owns the API app.\n"
            "  - With a Strava subscription: reactivate your app at https://www.strava.com/settings/api and re-run --sync.\n"
            "  - On a free Strava account: download your archive from Strava (Settings -> My Account -> "
            "Download or Delete Your Account) and import it with:\n"
            "      strava-visualizer --import-export /path/to/export.zip"
        )
    except strava_exc.RateLimitExceeded as e:
        _flush_batch()
        result.interrupted = True
        result.error_message = (
            f"Strava API rate limit reached ({e}). "
            f"Saved {result.activities_synced} activities so far; wait ~15 minutes and re-run --sync."
        )
    except (strava_exc.Fault, requests.RequestException) as e:
        _flush_batch()
        result.interrupted = True
        result.error_message = (
            f"Strava sync interrupted by API/network error: {e}. "
            f"Saved {result.activities_synced} activities so far; re-run --sync to continue."
        )
    except KeyboardInterrupt:
        _flush_batch()
        result.interrupted = True
        result.error_message = (
            f"Sync cancelled by user. Saved {result.activities_synced} activities so far."
        )

    return result
