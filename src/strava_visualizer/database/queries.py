"""Read-only SQL query functions decoupled from terminal rendering.

All queries target the ``strava-offline`` SQLite schema (``activity`` table plus an
optional ``bike`` table) and apply configured activity filters consistently via
``build_activity_filters()``.
"""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING, Any

from .filters import build_activity_filters

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig

_EMPTY_SUMMARY: dict[str, Any] = {
    "total_activities": 0,
    "total_distance": None,
    "total_moving_time": None,
    "total_elapsed_time": None,
    "total_elevation": None,
    "avg_distance": None,
    "avg_moving_time": None,
}

# Mapping of output record key -> activity column maximized for that personal record.
_PERSONAL_RECORD_COLUMNS: dict[str, str] = {
    "longest_distance": "distance",
    "longest_time": "moving_time",
    "highest_elevation": "total_elevation_gain",
}


def get_activity_summary(
    conn: sqlite3.Connection,
    config: StravaConfig | None = None,
) -> dict[str, Any]:
    """Fetch aggregate totals and averages across all matching activities."""
    where_clause, params = build_activity_filters(config)
    row = conn.execute(
        f"""
        SELECT
            COUNT(*) AS total_activities,
            SUM(distance) AS total_distance,
            SUM(moving_time) AS total_moving_time,
            SUM(elapsed_time) AS total_elapsed_time,
            SUM(total_elevation_gain) AS total_elevation,
            AVG(distance) AS avg_distance,
            AVG(moving_time) AS avg_moving_time
        FROM activity{where_clause}
        """,
        params,
    ).fetchone()
    return dict(row) if row is not None else dict(_EMPTY_SUMMARY)


def get_activity_types(
    conn: sqlite3.Connection,
    config: StravaConfig | None = None,
) -> list[dict[str, Any]]:
    """Fetch activity counts, distances, and moving times grouped by activity type."""
    where_clause, params = build_activity_filters(
        config, extra_conditions=["type IS NOT NULL"]
    )
    rows = conn.execute(
        f"""
        SELECT
            type,
            COUNT(*) AS count,
            SUM(distance) AS total_distance,
            SUM(moving_time) AS total_time
        FROM activity{where_clause}
        GROUP BY type
        ORDER BY count DESC
        """,
        params,
    ).fetchall()
    return [dict(row) for row in rows]


def get_monthly_stats(
    conn: sqlite3.Connection,
    year: int | None = None,
    config: StravaConfig | None = None,
) -> list[dict[str, Any]]:
    """Fetch chronological YYYY-MM activity counts, distances, and moving times."""
    extra_conditions = ["start_date IS NOT NULL"]
    extra_params: list[Any] = []
    if year is not None:
        extra_conditions.append("strftime('%Y', start_date) = ?")
        extra_params.append(str(year))

    where_clause, params = build_activity_filters(
        config, extra_conditions=extra_conditions, extra_params=extra_params
    )
    rows = conn.execute(
        f"""
        SELECT
            strftime('%Y-%m', start_date) AS month,
            COUNT(*) AS count,
            SUM(distance) AS total_distance,
            SUM(moving_time) AS total_time
        FROM activity{where_clause}
        GROUP BY strftime('%Y-%m', start_date)
        ORDER BY month
        """,
        params,
    ).fetchall()
    return [dict(row) for row in rows]


def get_recent_activities(
    conn: sqlite3.Connection,
    limit: int = 10,
    config: StravaConfig | None = None,
) -> list[dict[str, Any]]:
    """Fetch up to ``limit`` most recent activities ordered newest-first."""
    where_clause, params = build_activity_filters(config)
    params.append(limit)
    rows = conn.execute(
        f"""
        SELECT
            name,
            type,
            start_date,
            distance,
            moving_time,
            total_elevation_gain
        FROM activity{where_clause}
        ORDER BY start_date DESC
        LIMIT ?
        """,
        params,
    ).fetchall()
    return [dict(row) for row in rows]


def get_gear_stats(
    conn: sqlite3.Connection,
    config: StravaConfig | None = None,
) -> list[dict[str, Any]]:
    """Fetch activity statistics grouped by gear_id, joining bike names when available."""
    where_clause, params = build_activity_filters(
        config, extra_conditions=["activity.gear_id IS NOT NULL"]
    )
    try:
        rows = conn.execute(
            f"""
            SELECT
                activity.gear_id AS gear_id,
                bike.name AS gear_name,
                COUNT(*) AS count,
                SUM(activity.distance) AS total_distance,
                SUM(activity.moving_time) AS total_time
            FROM activity
            LEFT JOIN bike ON activity.gear_id = bike.id{where_clause}
            GROUP BY activity.gear_id, bike.name
            ORDER BY count DESC
            """,
            params,
        ).fetchall()
    except sqlite3.OperationalError:
        # Some exports only create the 'activity' table without a separate 'bike' table;
        # fall back to grouping by gear_id alone so the caller can display 'Gear <id>'.
        fallback_where, fallback_params = build_activity_filters(
            config, extra_conditions=["gear_id IS NOT NULL"]
        )
        rows = conn.execute(
            f"""
            SELECT
                gear_id,
                NULL AS gear_name,
                COUNT(*) AS count,
                SUM(distance) AS total_distance,
                SUM(moving_time) AS total_time
            FROM activity{fallback_where}
            GROUP BY gear_id
            ORDER BY count DESC
            """,
            fallback_params,
        ).fetchall()
    return [dict(row) for row in rows]


def get_personal_records(
    conn: sqlite3.Connection,
    config: StravaConfig | None = None,
) -> dict[str, dict[str, Any] | None]:
    """Fetch the top single activity for distance, moving time, and elevation gain."""
    records: dict[str, dict[str, Any] | None] = {}
    for key, column in _PERSONAL_RECORD_COLUMNS.items():
        where_clause, params = build_activity_filters(
            config, extra_conditions=[f"{column} IS NOT NULL"]
        )
        row = conn.execute(
            f"""
            SELECT name, type, {column}, start_date
            FROM activity{where_clause}
            ORDER BY {column} DESC
            LIMIT 1
            """,
            params,
        ).fetchone()
        records[key] = dict(row) if row is not None else None
    return records
