"""Queue configuration store — CAP-16."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings
from cgrc.models.queue import QueueConfig


class QueueConfigStore(ABC):
    @abstractmethod
    async def create(self, **fields: Any) -> dict[str, Any]:
        ...

    @abstractmethod
    async def list_queues(
        self,
        *,
        app_id: str | None = None,
        queue_kind: str | None = None,
        enabled_only: bool = False,
    ) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def get_by_key(self, app_id: str, queue_key: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def update(self, record_id: str, **fields: Any) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def delete(self, record_id: str) -> bool:
        ...


def _dict_from_row(row: dict[str, Any]) -> dict[str, Any]:
    return row


class MemoryQueueConfigStore(QueueConfigStore):
    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}

    def clear(self) -> None:
        self._items.clear()

    async def create(self, **fields: Any) -> dict[str, Any]:
        rid = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        row = {
            "id": rid,
            "app_id": fields["app_id"],
            "queue_key": fields["queue_key"],
            "display_name": fields["display_name"],
            "queue_kind": fields["queue_kind"],
            "description": fields.get("description"),
            "match_scenes": fields.get("match_scenes") or [],
            "match_policy_bundles": fields.get("match_policy_bundles") or [],
            "match_statuses": fields.get("match_statuses") or [],
            "priority": fields.get("priority", 100),
            "enabled": fields.get("enabled", True),
            "created_at": now,
            "updated_at": None,
        }
        self._items[rid] = row
        return row

    async def list_queues(
        self,
        *,
        app_id: str | None = None,
        queue_kind: str | None = None,
        enabled_only: bool = False,
    ) -> list[dict[str, Any]]:
        items = list(self._items.values())
        if app_id:
            items = [i for i in items if i["app_id"] == app_id]
        if queue_kind:
            items = [i for i in items if i["queue_kind"] == queue_kind]
        if enabled_only:
            items = [i for i in items if i.get("enabled")]
        items.sort(key=lambda x: (x.get("priority", 100), x.get("queue_key", "")))
        return items

    async def get_by_key(self, app_id: str, queue_key: str) -> dict[str, Any] | None:
        for item in self._items.values():
            if item["app_id"] == app_id and item["queue_key"] == queue_key:
                return item
        return None

    async def update(self, record_id: str, **fields: Any) -> dict[str, Any] | None:
        row = self._items.get(record_id)
        if not row:
            return None
        for k, v in fields.items():
            if v is not None and k in row:
                row[k] = v
        row["updated_at"] = datetime.now(timezone.utc).isoformat()
        return row

    async def delete(self, record_id: str) -> bool:
        return self._items.pop(record_id, None) is not None


_memory_queue_store = MemoryQueueConfigStore()


def get_memory_queue_config_store() -> MemoryQueueConfigStore:
    return _memory_queue_store


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE


def _orm_to_dict(row: QueueConfig) -> dict[str, Any]:
    return {
        "id": row.id,
        "app_id": row.app_id,
        "queue_key": row.queue_key,
        "display_name": row.display_name,
        "queue_kind": row.queue_kind,
        "description": row.description,
        "match_scenes": row.match_scenes_json or [],
        "match_policy_bundles": row.match_policy_bundles_json or [],
        "match_statuses": row.match_statuses_json or [],
        "priority": row.priority,
        "enabled": row.enabled,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


class DatabaseQueueConfigStore(QueueConfigStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, **fields: Any) -> dict[str, Any]:
        row = QueueConfig(
            id=str(uuid.uuid4()),
            app_id=fields["app_id"],
            queue_key=fields["queue_key"],
            display_name=fields["display_name"],
            queue_kind=fields["queue_kind"],
            description=fields.get("description"),
            match_scenes_json=fields.get("match_scenes") or [],
            match_policy_bundles_json=fields.get("match_policy_bundles") or [],
            match_statuses_json=fields.get("match_statuses") or [],
            priority=fields.get("priority", 100),
            enabled=fields.get("enabled", True),
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return _orm_to_dict(row)

    async def list_queues(
        self,
        *,
        app_id: str | None = None,
        queue_kind: str | None = None,
        enabled_only: bool = False,
    ) -> list[dict[str, Any]]:
        stmt = select(QueueConfig).order_by(QueueConfig.priority, QueueConfig.queue_key)
        if app_id:
            stmt = stmt.where(QueueConfig.app_id == app_id)
        if queue_kind:
            stmt = stmt.where(QueueConfig.queue_kind == queue_kind)
        if enabled_only:
            stmt = stmt.where(QueueConfig.enabled.is_(True))
        result = await self._session.execute(stmt)
        return [_orm_to_dict(r) for r in result.scalars().all()]

    async def get_by_key(self, app_id: str, queue_key: str) -> dict[str, Any] | None:
        stmt = select(QueueConfig).where(QueueConfig.app_id == app_id, QueueConfig.queue_key == queue_key)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return _orm_to_dict(row) if row else None

    async def update(self, record_id: str, **fields: Any) -> dict[str, Any] | None:
        stmt = select(QueueConfig).where(QueueConfig.id == record_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if not row:
            return None
        mapping = {
            "display_name": "display_name",
            "description": "description",
            "match_scenes": "match_scenes_json",
            "match_policy_bundles": "match_policy_bundles_json",
            "match_statuses": "match_statuses_json",
            "priority": "priority",
            "enabled": "enabled",
        }
        for src, attr in mapping.items():
            if src in fields and fields[src] is not None:
                setattr(row, attr, fields[src])
        row.updated_at = datetime.now(timezone.utc)
        await self._session.commit()
        await self._session.refresh(row)
        return _orm_to_dict(row)

    async def delete(self, record_id: str) -> bool:
        stmt = select(QueueConfig).where(QueueConfig.id == record_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if not row:
            return False
        await self._session.delete(row)
        await self._session.commit()
        return True
