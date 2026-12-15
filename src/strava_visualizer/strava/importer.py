"""Import Strava's official bulk export archive (.zip or activities.csv) into SQLite.

Supports free Strava accounts without needing a Strava API subscription by reading
the ``activities.csv`` file from Strava's official "Download or Delete Your Account"
archive and populating the same ``activity`` and ``bike`` tables used by ``--sync``.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import sqlite3
from typing import Any, TextIO
import zipfile

from .sync import SYNC_BATCH_SIZE, upsert_activities, upsert_gear

_STRAVA_CSV_DATE_FORMATS = (
    "%b %d, %Y, %I:%M:%S %p",   # Standard Strava bulk export: "Jan 15, 2024, 8:30:00 AM"
    "%B %d, %Y, %I:%M:%S %p",   # Full month name variant
    "%b %d, %Y, %H:%M:%S",      # 24-hour variant
    "%d %b %Y, %H:%M:%S",       # Day-first variant
    "%Y-%m-%dT%H:%M:%SZ",       # ISO-8601 UTC
    "%Y-%m-%d %H:%M:%S",        # SQLite timestamp
    "%Y-%m-%d",                 # Date only
)

_TRUE_VALUES = {"true", "1", "1.0", "yes"}
_FALSE_VALUES = {"false", "0", "0.0", "no"}


class StravaImportError(Exception):
    """Raised when a Strava export ZIP or CSV file cannot be parsed."""


@dataclass
class ImportResult:
    """Summary of a completed Strava CSV/ZIP import."""

    activities_imported: int = 0
    gear_imported: int = 0
    rows_skipped: int = 0


def _build_header_index(headers: list[str]) -> dict[str, list[int]]:
    """Map normalized header names to all column indices (handles duplicate Strava headers)."""
    index: dict[str, list[int]] = {}
    for col_idx, raw_name in enumerate(headers):
        name = raw_name.strip().lower()
        if name:
            index.setdefault(name, []).append(col_idx)
    return index


def _get_cell(row: list[str], index: dict[str, list[int]], header: str, *, prefer_last: bool = False) -> str:
    """Return the stripped cell value for ``header``, searching first-to-last or last-to-first."""
    positions = index.get(header.lower())
    if not positions:
        return ""
    ordered = reversed(positions) if prefer_last else positions
    for pos in ordered:
        if pos < len(row):
            val = row[pos].strip()
            if val:
                return val
    return ""


def _parse_float(raw: str) -> float | None:
    """Parse a numeric string, tolerating thousands commas and decimal dots."""
    text = raw.strip()
    if not text:
        return None
    # Strip thousands separators (e.g. "1,234.5"); if only a comma decimal exists ("12,34"), convert it.
    if "," in text and "." in text:
        text = text.replace(",", "")
    elif "," in text and len(text.split(",")[-1]) <= 2:
        text = text.replace(",", ".")
    else:
        text = text.replace(",", "")
    try:
        return float(text)
    except ValueError:
        return None


def _parse_duration_seconds(raw: str) -> int | None:
    """Parse duration in numeric seconds or 'HH:MM:SS' / 'MM:SS' format."""
    text = raw.strip()
    if not text:
        return None
    if ":" in text:
        parts = text.split(":")
        try:
            nums = [int(float(p)) for p in parts]
        except ValueError:
            return None
        if len(nums) == 3:
            return nums[0] * 3600 + nums[1] * 60 + nums[2]
        if len(nums) == 2:
            return nums[0] * 60 + nums[1]
        return None
    val = _parse_float(text)
    return int(round(val)) if val is not None else None


def _parse_bool(raw: str) -> bool | None:
    """Parse a Strava CSV boolean ('true'/'false'/'1'/'0'/'1.0'/'0.0')."""
    text = raw.strip().lower()
    if not text:
        return None
    if text in _TRUE_VALUES:
        return True
    if text in _FALSE_VALUES:
        return False
    return None


def _parse_export_date(raw: str) -> str | None:
    """Parse a Strava export Activity Date string into UTC ISO-8601 'YYYY-MM-DDTHH:MM:SSZ'."""
    text = raw.strip()
    if not text:
        return None

    normalized = text[:-1] + "+00:00" if text.endswith("Z") else text
    try:
        dt = datetime.fromisoformat(normalized)
        if dt.tzinfo is not None:
            dt = dt.astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        pass

    for fmt in _STRAVA_CSV_DATE_FORMATS:
        try:
            dt = datetime.strptime(text, fmt)
            return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        except ValueError:
            continue

    return text


def _extract_distance_meters(row: list[str], index: dict[str, list[int]]) -> float | None:
    """Extract distance in meters, handling Strava's duplicate km + meters Distance columns.

    Strava's official bulk export includes two columns both named 'Distance':
    the first is formatted in kilometers (summary column) and the second is raw
    meters. When two 'Distance' columns (or 'Distance.1') are present, prefer the
    second column as meters and fall back to multiplying the first column by 1000.
    """
    if "distance.1" in index:
        meters = _parse_float(_get_cell(row, index, "distance.1"))
        if meters is not None:
            return meters

    positions = index.get("distance", [])
    if len(positions) >= 2:
        raw_meters = row[positions[-1]].strip() if positions[-1] < len(row) else ""
        meters = _parse_float(raw_meters)
        if meters is not None:
            return meters
        raw_km = row[positions[0]].strip() if positions[0] < len(row) else ""
        km = _parse_float(raw_km)
        return km * 1000.0 if km is not None else None

    if len(positions) == 1:
        raw_val = row[positions[0]].strip() if positions[0] < len(row) else ""
        return _parse_float(raw_val)

    return None


def _parse_csv_row(
    row: list[str],
    headers: list[str],
    index: dict[str, list[int]],
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Parse one CSV row into (activity_row, optional_gear_row)."""
    raw_id = _get_cell(row, index, "activity id")
    if not raw_id:
        return None, None
    try:
        activity_id = int(float(raw_id))
    except ValueError:
        return None, None

    name = _get_cell(row, index, "activity name") or None
    activity_type = _get_cell(row, index, "activity type") or None
    start_date = _parse_export_date(_get_cell(row, index, "activity date"))
    # Prefer the later raw numeric 'Elapsed Time' column when Strava includes duplicates.
    elapsed_time = _parse_duration_seconds(_get_cell(row, index, "elapsed time", prefer_last=True))
    moving_time = _parse_duration_seconds(_get_cell(row, index, "moving time"))
    distance = _extract_distance_meters(row, index)
    elevation = _parse_float(_get_cell(row, index, "elevation gain"))
    commute = _parse_bool(_get_cell(row, index, "commute", prefer_last=True))
    trainer = _parse_bool(_get_cell(row, index, "trainer"))
    filename = _get_cell(row, index, "filename")
    upload_id = _get_cell(row, index, "upload id") or None

    gear_name = _get_cell(row, index, "activity gear") or None
    bike_col = _get_cell(row, index, "bike") or None
    gear_id: str | None = None
    gear_row: dict[str, Any] | None = None

    if gear_name or bike_col:
        # Use explicit bike column as ID when distinct, otherwise derive a stable ID from gear name.
        display_name = gear_name or bike_col
        gear_id = bike_col if bike_col and bike_col != gear_name else f"gear:{display_name}"
        gear_row = {
            "id": gear_id,
            "name": display_name,
            "json": json.dumps({"id": gear_id, "name": display_name, "source": "strava_export"}),
        }

    # Build a lossless dict snapshot of non-empty CSV fields for the raw json column.
    raw_snapshot = {
        headers[i].strip(): row[i].strip()
        for i in range(min(len(headers), len(row)))
        if headers[i].strip() and row[i].strip()
    }

    activity_row = {
        "id": activity_id,
        "upload_id": upload_id,
        "name": name,
        "start_date": start_date,
        "moving_time": moving_time,
        "elapsed_time": elapsed_time,
        "distance": distance,
        "total_elevation_gain": elevation,
        "gear_id": gear_id,
        "type": activity_type,
        "sport_type": activity_type,
        "commute": commute,
        "trainer": trainer,
        "has_location_data": bool(filename),
        "json": json.dumps(raw_snapshot),
    }
    return activity_row, gear_row


def _import_csv_stream(
    stream: TextIO,
    conn: sqlite3.Connection,
    *,
    batch_size: int = SYNC_BATCH_SIZE,
) -> ImportResult:
    """Read rows from an activities.csv text stream and upsert them into SQLite."""
    reader = csv.reader(stream)
    try:
        headers = next(reader)
    except StopIteration as e:
        raise StravaImportError("The activities.csv file is empty.") from e

    index = _build_header_index(headers)
    if "activity id" not in index:
        raise StravaImportError(
            "Invalid Strava CSV: missing required 'Activity ID' column. "
            "Expected Strava's official 'activities.csv' export."
        )

    result = ImportResult()
    activity_batch: list[dict[str, Any]] = []
    seen_gear: dict[str, dict[str, Any]] = {}

    for row in reader:
        if not any(cell.strip() for cell in row):
            continue
        activity_row, gear_row = _parse_csv_row(row, headers, index)
        if activity_row is None:
            result.rows_skipped += 1
            continue

        activity_batch.append(activity_row)
        if gear_row is not None:
            seen_gear[gear_row["id"]] = gear_row

        if len(activity_batch) >= batch_size:
            result.activities_imported += upsert_activities(conn, activity_batch)
            activity_batch.clear()

    if activity_batch:
        result.activities_imported += upsert_activities(conn, activity_batch)

    if seen_gear:
        result.gear_imported = upsert_gear(conn, seen_gear.values())

    return result


def _find_activities_csv_in_zip(archive: zipfile.ZipFile) -> str:
    """Locate activities.csv inside a Strava export ZIP archive."""
    for member in archive.namelist():
        if member.endswith("/"):
            continue
        if Path(member).name.lower() == "activities.csv":
            return member
    raise StravaImportError(
        "Could not find 'activities.csv' inside the ZIP archive. "
        "Ensure you selected the archive from Strava (Settings -> My Account -> Download or Delete Your Account)."
    )


def import_strava_export(
    export_path: str | Path,
    conn: sqlite3.Connection,
    *,
    batch_size: int = SYNC_BATCH_SIZE,
) -> ImportResult:
    """Import activities and gear from a Strava export .zip archive or activities.csv file."""
    path = Path(export_path).expanduser().resolve()
    if not path.exists():
        raise StravaImportError(f"Export file does not exist: {path}")
    if not path.is_file():
        raise StravaImportError(f"Export path is not a file: {path}")

    if path.suffix.lower() == ".zip" or zipfile.is_zipfile(path):
        try:
            with zipfile.ZipFile(path, "r") as archive:
                csv_member = _find_activities_csv_in_zip(archive)
                with archive.open(csv_member, "r") as raw_bytes:
                    text_stream = io.TextIOWrapper(raw_bytes, encoding="utf-8-sig", newline="")
                    return _import_csv_stream(text_stream, conn, batch_size=batch_size)
        except zipfile.BadZipFile as e:
            raise StravaImportError(f"Corrupt or invalid ZIP archive '{path}': {e}") from e

    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as text_stream:
            return _import_csv_stream(text_stream, conn, batch_size=batch_size)
    except OSError as e:
        raise StravaImportError(f"Failed to read CSV file '{path}': {e}") from e
