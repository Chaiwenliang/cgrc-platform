"""Operation audit log persistence — CAP-16."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings
from cgrc.models.audit import OperationLog


class AuditLogStore(ABC):
    @abstractmethod
    async def append(
        self,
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
        ...

    @abstractmethod
    async def list_logs(
        self,
        *,
        app_id: str | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        ...


class MemoryAuditLogStore(AuditLogStore):
    def __init__(self) -> None:
        self._items: list[dict[str, Any]] = []

    def clear(self) -> None:
        self._items.clear()

    async def append(
        self,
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
        now = datetime.now(timezone.utc).isoformat()
        row = {
            "id": str(uuid.uuid4()),
            "app_id": app_id,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "action": action,
            "operator_id": operator_id,
            "operator_name": operator_name,
            "summary": summary,
            "detail": detail or {},
            "created_at": now,
        }
        self._items.append(row)
        return row

    async def list_logs(
        self,
        *,
        app_id: str | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        items = list(self._items)
        if app_id:
            items = [i for i in items if i["app_id"] == app_id]
        if entity_type:
            items = [i for i in items if i["entity_type"] == entity_type]
        if entity_id:
            items = [i for i in items if i["entity_id"] == entity_id]
        items.sort(key=lambda x: x.get("created_at") or "", reverse=True)
        return items[offset : offset + limit]


_memory_store = MemoryAuditLogStore()


def get_memory_audit_log_store() -> MemoryAuditLogStore:
    return _memory_store


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE


def _row_to_dict(row: OperationLog) -> dict[str, Any]:
    return {
        "id": row.id,
        "app_id": row.app_id,
        "entity_type": row.entity_type,
        "entity_id": row.entity_id,
        "action": row.action,
        "operator_id": row.operator_id,
        "operator_name": row.operator_name,
        "summary": row.summary,
        "detail": row.detail_json or {},
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


class DatabaseAuditLogStore(AuditLogStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def append(
        self,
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
        row = OperationLog(
            id=str(uuid.uuid4()),
            app_id=app_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            operator_id=operator_id,
            operator_name=operator_name,
            summary=summary,
            detail_json=detail or {},
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return _row_to_dict(row)

    async def list_logs(
        self,
        *,
        app_id: str | None = None,
        entity_type: str | None = None,
        entity_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        stmt = select(OperationLog).order_by(OperationLog.created_at.desc())
        if app_id:
            stmt = stmt.where(OperationLog.app_id == app_id)
        if entity_type:
            stmt = stmt.where(OperationLog.entity_type == entity_type)
        if entity_id:
            stmt = stmt.where(OperationLog.entity_id == entity_id)
        stmt = stmt.offset(offset).limit(limit)
        result = await self._session.execute(stmt)
        return [_row_to_dict(r) for r in result.scalars().all()]
