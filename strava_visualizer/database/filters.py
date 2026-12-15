"""Shared parameterized SQL WHERE-clause builder for activity queries."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Sequence

if TYPE_CHECKING:
    from ..config.config_manager import StravaConfig


def build_activity_filters(
    config: StravaConfig | None = None,
    extra_conditions: Sequence[str] | None = None,
    extra_params: Sequence[Any] | None = None,
) -> tuple[str, list[Any]]:
    """Build a parameterized SQL WHERE clause from config filters and caller conditions.

    Every predicate is wrapped in parentheses before joining with AND so OR clauses
    (such as ``trainer = 0 OR trainer IS NULL``) can never leak across AND boundaries
    due to SQL operator precedence.

    Args:
        config: Active configuration holding exclude_trainer/exclude_commute/min_distance.
        extra_conditions: Additional SQL boolean expressions required by a specific query.
        extra_params: Bind parameter values matching '?' placeholders in extra_conditions.

    Returns:
        A ``(where_clause, params)`` tuple where ``where_clause`` is either ``""``
        or ``" WHERE (<c1>) AND (<c2>) ..."``.
    """
    conditions: list[str] = []
    params: list[Any] = []

    if extra_conditions:
        for cond in extra_conditions:
            conditions.append(f"({cond})")
    if extra_params:
        params.extend(extra_params)

    if config is not None:
        if config.exclude_trainer():
            conditions.append("(trainer = 0 OR trainer IS NULL)")

        if config.exclude_commute():
            conditions.append("(commute = 0 OR commute IS NULL)")

        min_distance = config.get_min_distance()
        if min_distance > 0:
            conditions.append("(distance >= ?)")
            params.append(min_distance)

    where_clause = " WHERE " + " AND ".join(conditions) if conditions else ""
    return where_clause, params
