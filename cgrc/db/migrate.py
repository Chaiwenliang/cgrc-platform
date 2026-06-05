"""Lightweight schema patches for dev SQLite DBs created before CAP-15."""

from __future__ import annotations

from sqlalchemy import inspect, text


# (table, column, sqlite column ddl)
_SQLITE_PATCHES: tuple[tuple[str, str, str], ...] = (
    ("reviewer_accounts", "permissions_json", "TEXT NOT NULL DEFAULT '[]'"),
    ("reviewer_accounts", "queue_keys_json", "TEXT NOT NULL DEFAULT '[]'"),
    ("managed_apps", "products_json", "TEXT NOT NULL DEFAULT '[]'"),
    ("managed_apps", "owner_reviewer_id", "VARCHAR(64)"),
    ("managed_apps", "integration_json", "TEXT NOT NULL DEFAULT '{}'"),
    ("registration_events", "decision", "VARCHAR(32)"),
    ("governance_standards", "successor_standard_key", "VARCHAR(64)"),
    ("governance_standards", "bound_queue_keys_json", "TEXT NOT NULL DEFAULT '[]'"),
    ("governance_standards", "bound_scenes_json", "TEXT NOT NULL DEFAULT '[]'"),
    ("strategy_policies", "owner_id", "VARCHAR(64)"),
    ("strategy_policies", "owner_name", "VARCHAR(128)"),
    ("strategy_policies", "business_owner", "VARCHAR(128)"),
    ("strategy_policies", "goal_summary", "TEXT"),
    ("strategy_policies", "expected_effect", "TEXT"),
    ("content_reviews", "queue_key", "VARCHAR(64)"),
    ("content_reviews", "model_hints_json", "TEXT"),
)


def list_missing_schema_columns_sync(connection) -> list[tuple[str, str]]:
    """Return (table, column) pairs still absent — for health checks."""
    insp = inspect(connection)
    tables = set(insp.get_table_names())
    missing: list[tuple[str, str]] = []
    for table, column, _ddl in _SQLITE_PATCHES:
        if table not in tables:
            continue
        existing = {c["name"] for c in insp.get_columns(table)}
        if column not in existing:
            missing.append((table, column))
    return missing


def apply_schema_patches_sync(connection) -> list[tuple[str, str]]:
    """Add columns that create_all will not backfill on existing tables.

    Returns columns that were added as (table, column) pairs.
    """
    insp = inspect(connection)
    tables = set(insp.get_table_names())
    added: list[tuple[str, str]] = []
    for table, column, ddl in _SQLITE_PATCHES:
        if table not in tables:
            continue
        existing = {c["name"] for c in insp.get_columns(table)}
        if column in existing:
            continue
        connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
        added.append((table, column))
    return added
