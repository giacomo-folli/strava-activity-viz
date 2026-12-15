"""Read-only SQL query functions decoupled from terminal rendering."""

from __future__ import annotations

import sqlite3
from typing import TYPE_CHECKING, Any

from .filters import build_activity_filters

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig


def get_activity_summary(
    conn: sqlite3.Connection,
    config: StravaConfig | None = None,
) -> dict[str, Any]:
    """Fetch aggregate activity summary statistics."""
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
    return dict(row) if row is not None else {
        "total_activities": 0,
        "total_distance": None,
        "total_moving_time": None,
        "total_elapsed_time": None,
        "total_elevation": None,
        "avg_distance": None,
        "avg_moving_time": None,
    }


def get_activity_types(
    conn: sqlite3.Connection,
    config: StravaConfig | None = None,
) -> list[dict[str, Any]]:
    """Fetch activity counts, distances, and times grouped by type."""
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
    """Fetch monthly activity counts, distances, and moving times."""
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
    """Fetch the most recent activities ordered by start_date descending."""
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
    """Fetch activity statistics grouped by gear using a LEFT JOIN against bike."""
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
        # Gracefully support databases without a bike table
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
    """Fetch personal record activities for distance, moving time, and elevation gain."""
    record_queries = {
        "longest_distance": ("distance", "distance"),
        "longest_time": ("moving_time", "moving_time"),
        "highest_elevation": ("total_elevation_gain", "total_elevation_gain"),
    }
    records: dict[str, dict[str, Any] | None] = {}
    for key, (column, order_col) in record_queries.items():
        where_clause, params = build_activity_filters(
            config, extra_conditions=[f"{column} IS NOT NULL"]
        )
        row = conn.execute(
            f"""
            SELECT name, type, {column}, start_date
            FROM activity{where_clause}
            ORDER BY {order_col} DESC
            LIMIT 1
            """,
            params,
        ).fetchone()
        records[key] = dict(row) if row is not None else None
    return records
