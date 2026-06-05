"""User tag persistence — CAP-06."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings


def _user_key(app_id: str, user_id: str) -> str:
    return f"{app_id}:{user_id}"


def _is_active(record: dict[str, Any], now: datetime) -> bool:
    expires = record.get("expires_at")
    if expires and expires <= now:
        return False
    return True


class TagStore(ABC):
    @abstractmethod
    async def list_tags(self, app_id: str, user_id: str) -> list[str]:
        ...

    @abstractmethod
    async def add_tag(
        self,
        *,
        app_id: str,
        user_id: str,
        tag_code: str,
        source: str = "manual",
        expires_at: datetime | None = None,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def remove_tag(self, app_id: str, user_id: str, tag_code: str) -> bool:
        ...


class MemoryTagStore(TagStore):
    def __init__(self) -> None:
        self._records: dict[str, list[dict[str, Any]]] = {}

    def clear(self) -> None:
        self._records.clear()

    async def list_tags(self, app_id: str, user_id: str) -> list[str]:
        now = datetime.now(timezone.utc)
        records = self._records.get(_user_key(app_id, user_id), [])
        return [r["tag_code"] for r in records if _is_active(r, now)]

    async def add_tag(
        self,
        *,
        app_id: str,
        user_id: str,
        tag_code: str,
        source: str = "manual",
        expires_at: datetime | None = None,
    ) -> dict[str, Any]:
        key = _user_key(app_id, user_id)
        records = self._records.setdefault(key, [])
        for r in records:
            if r["tag_code"] == tag_code:
                r["source"] = source
                r["expires_at"] = expires_at
                return r
        record = {
            "id": str(uuid.uuid4()),
            "app_id": app_id,
            "user_id": user_id,
            "tag_code": tag_code,
            "source": source,
            "expires_at": expires_at,
            "created_at": datetime.now(timezone.utc),
        }
        records.append(record)
        return record

    async def remove_tag(self, app_id: str, user_id: str, tag_code: str) -> bool:
        key = _user_key(app_id, user_id)
        records = self._records.get(key, [])
        for i, r in enumerate(records):
            if r["tag_code"] == tag_code:
                records.pop(i)
                return True
        return False


class DatabaseTagStore(TagStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_tags(self, app_id: str, user_id: str) -> list[str]:
        from cgrc.models.user import UserTag

        now = datetime.now(timezone.utc)
        stmt = select(UserTag).where(UserTag.app_id == app_id, UserTag.user_id == user_id)
        result = await self._session.execute(stmt)
        tags = []
        for row in result.scalars().all():
            if row.expires_at is None or row.expires_at > now:
                tags.append(row.tag_code)
        return tags

    async def add_tag(
        self,
        *,
        app_id: str,
        user_id: str,
        tag_code: str,
        source: str = "manual",
        expires_at: datetime | None = None,
    ) -> dict[str, Any]:
        from cgrc.models.user import UserTag

        stmt = select(UserTag).where(
            UserTag.app_id == app_id,
            UserTag.user_id == user_id,
            UserTag.tag_code == tag_code,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row:
            row.source = source
            row.expires_at = expires_at
        else:
            row = UserTag(
                id=str(uuid.uuid4()),
                app_id=app_id,
                user_id=user_id,
                tag_code=tag_code,
                source=source,
                expires_at=expires_at,
            )
            self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return {
            "id": row.id,
            "app_id": row.app_id,
            "user_id": row.user_id,
            "tag_code": row.tag_code,
            "source": row.source,
            "expires_at": row.expires_at,
        }

    async def remove_tag(self, app_id: str, user_id: str, tag_code: str) -> bool:
        from cgrc.models.user import UserTag

        stmt = select(UserTag).where(
            UserTag.app_id == app_id,
            UserTag.user_id == user_id,
            UserTag.tag_code == tag_code,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if not row:
            return False
        await self._session.delete(row)
        await self._session.commit()
        return True


_memory_tag_store = MemoryTagStore()


def get_memory_tag_store() -> MemoryTagStore:
    return _memory_tag_store


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE
