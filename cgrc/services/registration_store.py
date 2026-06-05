"""Registration blocklist and event persistence — CAP-08."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings


class RegistrationStore(ABC):
    @abstractmethod
    async def is_blocked(self, app_id: str, kind: str, value: str) -> bool:
        ...

    @abstractmethod
    async def add_blocklist(
        self,
        *,
        app_id: str,
        kind: str,
        value: str,
        reason: str | None = None,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def count_registrations_by_ip(
        self,
        app_id: str,
        ip: str,
        *,
        window_hours: int = 24,
    ) -> int:
        ...

    @abstractmethod
    async def record_registration(
        self,
        *,
        app_id: str,
        user_id: str,
        ip: str | None = None,
        device_id: str | None = None,
        phone_hash: str | None = None,
        channel: str | None = None,
        decision: str | None = None,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def count_by_app(self, app_id: str) -> int:
        ...

    @abstractmethod
    async def list_by_app(self, app_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        ...


class MemoryRegistrationStore(RegistrationStore):
    def __init__(self) -> None:
        self._blocklist: set[tuple[str, str, str]] = set()
        self._events: list[dict[str, Any]] = []

    def clear(self) -> None:
        self._blocklist.clear()
        self._events.clear()

    async def is_blocked(self, app_id: str, kind: str, value: str) -> bool:
        return (app_id, kind, value) in self._blocklist

    async def add_blocklist(
        self,
        *,
        app_id: str,
        kind: str,
        value: str,
        reason: str | None = None,
    ) -> dict[str, Any]:
        self._blocklist.add((app_id, kind, value))
        return {
            "id": str(uuid.uuid4()),
            "app_id": app_id,
            "kind": kind,
            "value": value,
            "reason": reason,
        }

    async def count_registrations_by_ip(
        self,
        app_id: str,
        ip: str,
        *,
        window_hours: int = 24,
    ) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)
        return sum(
            1
            for e in self._events
            if e["app_id"] == app_id and e.get("ip") == ip and e["created_at"] >= cutoff
        )

    async def record_registration(
        self,
        *,
        app_id: str,
        user_id: str,
        ip: str | None = None,
        device_id: str | None = None,
        phone_hash: str | None = None,
        channel: str | None = None,
        decision: str | None = None,
    ) -> dict[str, Any]:
        record = {
            "id": str(uuid.uuid4()),
            "app_id": app_id,
            "user_id": user_id,
            "ip": ip,
            "device_id": device_id,
            "phone_hash": phone_hash,
            "channel": channel,
            "decision": decision,
            "created_at": datetime.now(timezone.utc),
        }
        self._events.append(record)
        return record

    async def count_by_app(self, app_id: str) -> int:
        return sum(1 for e in self._events if e["app_id"] == app_id)

    async def list_by_app(self, app_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        items = [e for e in self._events if e["app_id"] == app_id]
        items.sort(key=lambda x: x["created_at"], reverse=True)
        return items[:limit]


class DatabaseRegistrationStore(RegistrationStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def is_blocked(self, app_id: str, kind: str, value: str) -> bool:
        from cgrc.models.user import RegistrationBlocklist

        stmt = select(RegistrationBlocklist.id).where(
            RegistrationBlocklist.app_id == app_id,
            RegistrationBlocklist.kind == kind,
            RegistrationBlocklist.value == value,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def add_blocklist(
        self,
        *,
        app_id: str,
        kind: str,
        value: str,
        reason: str | None = None,
    ) -> dict[str, Any]:
        from cgrc.models.user import RegistrationBlocklist

        stmt = select(RegistrationBlocklist).where(
            RegistrationBlocklist.app_id == app_id,
            RegistrationBlocklist.kind == kind,
            RegistrationBlocklist.value == value,
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row:
            row.reason = reason
        else:
            row = RegistrationBlocklist(
                id=str(uuid.uuid4()),
                app_id=app_id,
                kind=kind,
                value=value,
                reason=reason,
            )
            self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return {
            "id": row.id,
            "app_id": row.app_id,
            "kind": row.kind,
            "value": row.value,
            "reason": row.reason,
        }

    async def count_registrations_by_ip(
        self,
        app_id: str,
        ip: str,
        *,
        window_hours: int = 24,
    ) -> int:
        from cgrc.models.user import RegistrationEvent

        cutoff = datetime.now(timezone.utc) - timedelta(hours=window_hours)
        stmt = (
            select(func.count())
            .select_from(RegistrationEvent)
            .where(
                RegistrationEvent.app_id == app_id,
                RegistrationEvent.ip == ip,
                RegistrationEvent.created_at >= cutoff,
            )
        )
        result = await self._session.execute(stmt)
        return int(result.scalar_one())

    async def record_registration(
        self,
        *,
        app_id: str,
        user_id: str,
        ip: str | None = None,
        device_id: str | None = None,
        phone_hash: str | None = None,
        channel: str | None = None,
        decision: str | None = None,
    ) -> dict[str, Any]:
        from cgrc.models.user import RegistrationEvent

        row = RegistrationEvent(
            id=str(uuid.uuid4()),
            app_id=app_id,
            user_id=user_id,
            ip=ip,
            device_id=device_id,
            phone_hash=phone_hash,
            channel=channel,
            decision=decision,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return {
            "id": row.id,
            "app_id": row.app_id,
            "user_id": row.user_id,
            "ip": row.ip,
            "device_id": row.device_id,
            "phone_hash": row.phone_hash,
            "channel": row.channel,
            "decision": row.decision,
            "created_at": row.created_at,
        }

    async def count_by_app(self, app_id: str) -> int:
        from cgrc.models.user import RegistrationEvent

        stmt = select(func.count()).select_from(RegistrationEvent).where(RegistrationEvent.app_id == app_id)
        result = await self._session.execute(stmt)
        return int(result.scalar_one())

    async def list_by_app(self, app_id: str, *, limit: int = 50) -> list[dict[str, Any]]:
        from cgrc.models.user import RegistrationEvent

        stmt = (
            select(RegistrationEvent)
            .where(RegistrationEvent.app_id == app_id)
            .order_by(RegistrationEvent.created_at.desc())
            .limit(limit)
        )
        result = await self._session.execute(stmt)
        return [
            {
                "id": row.id,
                "app_id": row.app_id,
                "user_id": row.user_id,
                "ip": row.ip,
                "device_id": row.device_id,
                "phone_hash": row.phone_hash,
                "channel": row.channel,
                "decision": row.decision,
                "created_at": row.created_at,
            }
            for row in result.scalars().all()
        ]


_memory_registration_store = MemoryRegistrationStore()


def get_memory_registration_store() -> MemoryRegistrationStore:
    return _memory_registration_store


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE
