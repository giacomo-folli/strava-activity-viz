"""Shared SQL filter builder for activity queries."""


def build_activity_filters(config=None, extra_conditions=None, extra_params=None):
    """Build a parameterized SQL WHERE clause from config filters and extra conditions.

    Returns:
        tuple[str, list]: (where_clause, params) where where_clause is either
        "" or " WHERE <cond1> AND <cond2> ...".
    """
    conditions = []
    params = []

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
