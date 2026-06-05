"""Audit log recording helpers — CAP-16."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from cgrc.services.audit_log_store import (
    AuditLogStore,
    DatabaseAuditLogStore,
    get_memory_audit_log_store,
    use_database_backend,
)


@asynccontextmanager
async def open_audit_log_store() -> AsyncGenerator[AuditLogStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseAuditLogStore(session)
    else:
        yield get_memory_audit_log_store()


async def record_operation(
    *,
    app_id: str,
    entity_type: str,
    entity_id: str,
    action: str,
    operator_id: str,
    operator_name: str | None = None,
    summary: str | None = None,
    detail: dict[str, Any] | None = None,
) -> dict[str, Any]:
    async with open_audit_log_store() as store:
        return await store.append(
            app_id=app_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            operator_id=operator_id,
            operator_name=operator_name,
            summary=summary,
            detail=detail,
        )
