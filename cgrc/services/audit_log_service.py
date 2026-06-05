"""Audit log search helpers — CAP-20."""

from __future__ import annotations

from typing import Any

from cgrc.services.audit_log_store import (
    DatabaseAuditLogStore,
    get_memory_audit_log_store,
    use_database_backend,
)


def _audit_search_blob(item: dict[str, Any]) -> str:
    parts = [
        item.get("action"),
        item.get("entity_type"),
        item.get("entity_id"),
        item.get("operator_id"),
        item.get("operator_name"),
        item.get("summary"),
    ]
    detail = item.get("detail") or {}
    if isinstance(detail, dict):
        parts.extend(str(v) for v in detail.values())
    else:
        parts.append(str(detail))
    return " ".join(str(p) for p in parts if p).lower()


def _contains(haystack: str | None, needle: str | None) -> bool:
    if not needle:
        return True
    if not haystack:
        return False
    return needle.lower() in haystack.lower()


def filter_audit_logs(
    items: list[dict[str, Any]],
    *,
    entity_type: str | None = None,
    entity_id: str | None = None,
    action: str | None = None,
    operator_id: str | None = None,
    q: str | None = None,
) -> list[dict[str, Any]]:
    filtered = list(items)
    if entity_type:
        filtered = [i for i in filtered if i.get("entity_type") == entity_type]
    if entity_id:
        filtered = [i for i in filtered if _contains(i.get("entity_id"), entity_id)]
    if action:
        filtered = [i for i in filtered if _contains(i.get("action"), action)]
    if operator_id:
        filtered = [
            i
            for i in filtered
            if _contains(i.get("operator_id"), operator_id) or _contains(i.get("operator_name"), operator_id)
        ]
    if q:
        needle = q.lower()
        filtered = [i for i in filtered if needle in _audit_search_blob(i)]
    filtered.sort(key=lambda x: x.get("created_at") or "", reverse=True)
    return filtered


async def search_audit_logs(
    *,
    app_id: str | None = None,
    entity_type: str | None = None,
    entity_id: str | None = None,
    action: str | None = None,
    operator_id: str | None = None,
    q: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseAuditLogStore(session)
            raw = await store.list_logs(app_id=app_id, limit=5000, offset=0)
    else:
        store = get_memory_audit_log_store()
        raw = await store.list_logs(app_id=app_id, limit=5000, offset=0)

    filtered = filter_audit_logs(
        raw,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        operator_id=operator_id,
        q=q,
    )
    total = len(filtered)
    page = filtered[offset : offset + limit]
    return {
        "items": page,
        "total": total,
        "offset": offset,
        "limit": limit,
        "filters": {
            "app_id": app_id,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "action": action,
            "operator_id": operator_id,
            "q": q,
        },
    }
