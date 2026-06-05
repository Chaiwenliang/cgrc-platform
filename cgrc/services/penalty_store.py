"""Penalty persistence and restriction queries — CAP-05."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings
from cgrc.core.enums import PenaltyAction, PenaltyStatus
from cgrc.services.penalty import Penalty, can_submit_content, restrictions_payload


def _user_key(app_id: str, user_id: str) -> str:
    return f"{app_id}:{user_id}"


def _record_to_penalty(record: dict[str, Any]) -> Penalty:
    expires = record.get("expires_at")
    if isinstance(expires, str):
        expires = datetime.fromisoformat(expires)
    return Penalty(
        action=PenaltyAction(record["action"]),
        status=PenaltyStatus(record["status"]),
        expires_at=expires,
    )


class PenaltyStore(ABC):
    @abstractmethod
    async def list_penalties(self, app_id: str, user_id: str) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def apply_penalty(
        self,
        *,
        app_id: str,
        user_id: str,
        action: PenaltyAction,
        reason_code: str | None = None,
        source: str = "manual",
        duration_sec: int | None = None,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def revoke_penalty(self, penalty_id: str) -> bool:
        ...

    @abstractmethod
    async def get_penalty(self, penalty_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def update_penalty_status(self, penalty_id: str, status: PenaltyStatus) -> bool:
        ...

    @abstractmethod
    async def list_by_app(self, app_id: str) -> list[dict[str, Any]]:
        ...

    async def get_restrictions(self, app_id: str, user_id: str) -> dict[str, Any]:
        records = await self.list_penalties(app_id, user_id)
        penalties = [_record_to_penalty(r) for r in records]
        return restrictions_payload(penalties)

    async def check_can_submit(self, app_id: str, user_id: str, scene) -> tuple[bool, str | None]:
        records = await self.list_penalties(app_id, user_id)
        penalties = [_record_to_penalty(r) for r in records]
        return can_submit_content(penalties, scene)


class MemoryPenaltyStore(PenaltyStore):
    def __init__(self) -> None:
        self._records: dict[str, list[dict[str, Any]]] = {}

    def clear(self) -> None:
        self._records.clear()

    async def list_penalties(self, app_id: str, user_id: str) -> list[dict[str, Any]]:
        return list(self._records.get(_user_key(app_id, user_id), []))

    async def apply_penalty(
        self,
        *,
        app_id: str,
        user_id: str,
        action: PenaltyAction,
        reason_code: str | None = None,
        source: str = "manual",
        duration_sec: int | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(seconds=duration_sec) if duration_sec else None
        record = {
            "id": str(uuid.uuid4()),
            "app_id": app_id,
            "user_id": user_id,
            "action": action.value,
            "status": PenaltyStatus.ACTIVE.value,
            "reason_code": reason_code,
            "source": source,
            "expires_at": expires_at,
            "created_at": now,
            "revoked_at": None,
        }
        key = _user_key(app_id, user_id)
        self._records.setdefault(key, []).append(record)
        return record

    async def revoke_penalty(self, penalty_id: str) -> bool:
        for records in self._records.values():
            for r in records:
                if r["id"] == penalty_id and r["status"] in (
                    PenaltyStatus.ACTIVE.value,
                    PenaltyStatus.APPEALING.value,
                ):
                    r["status"] = PenaltyStatus.REVOKED.value
                    r["revoked_at"] = datetime.now(timezone.utc)
                    return True
        return False

    async def get_penalty(self, penalty_id: str) -> dict[str, Any] | None:
        for records in self._records.values():
            for r in records:
                if r["id"] == penalty_id:
                    return r
        return None

    async def update_penalty_status(self, penalty_id: str, status: PenaltyStatus) -> bool:
        record = await self.get_penalty(penalty_id)
        if not record:
            return False
        record["status"] = status.value
        if status == PenaltyStatus.REVOKED:
            record["revoked_at"] = datetime.now(timezone.utc)
        return True

    async def list_by_app(self, app_id: str) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for records in self._records.values():
            for r in records:
                if r["app_id"] == app_id:
                    items.append(r)
        return items


class DatabasePenaltyStore(PenaltyStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_dict(self, row) -> dict[str, Any]:
        from cgrc.models.user import UserPenalty

        assert isinstance(row, UserPenalty)
        return {
            "id": row.id,
            "app_id": row.app_id,
            "user_id": row.user_id,
            "action": row.action,
            "status": row.status,
            "reason_code": row.reason_code,
            "source": row.source,
            "expires_at": row.expires_at,
            "created_at": row.created_at,
            "revoked_at": row.revoked_at,
        }

    async def list_penalties(self, app_id: str, user_id: str) -> list[dict[str, Any]]:
        from cgrc.models.user import UserPenalty

        stmt = select(UserPenalty).where(
            UserPenalty.app_id == app_id,
            UserPenalty.user_id == user_id,
        )
        result = await self._session.execute(stmt)
        return [self._to_dict(r) for r in result.scalars().all()]

    async def apply_penalty(
        self,
        *,
        app_id: str,
        user_id: str,
        action: PenaltyAction,
        reason_code: str | None = None,
        source: str = "manual",
        duration_sec: int | None = None,
    ) -> dict[str, Any]:
        from cgrc.models.user import UserPenalty

        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(seconds=duration_sec) if duration_sec else None
        row = UserPenalty(
            id=str(uuid.uuid4()),
            app_id=app_id,
            user_id=user_id,
            action=action.value,
            status=PenaltyStatus.ACTIVE.value,
            reason_code=reason_code,
            source=source,
            expires_at=expires_at,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def revoke_penalty(self, penalty_id: str) -> bool:
        from cgrc.models.user import UserPenalty

        row = await self._session.get(UserPenalty, penalty_id)
        if not row or row.status not in (PenaltyStatus.ACTIVE.value, PenaltyStatus.APPEALING.value):
            return False
        row.status = PenaltyStatus.REVOKED.value
        row.revoked_at = datetime.now(timezone.utc)
        await self._session.commit()
        return True

    async def get_penalty(self, penalty_id: str) -> dict[str, Any] | None:
        from cgrc.models.user import UserPenalty

        row = await self._session.get(UserPenalty, penalty_id)
        return self._to_dict(row) if row else None

    async def update_penalty_status(self, penalty_id: str, status: PenaltyStatus) -> bool:
        from cgrc.models.user import UserPenalty

        row = await self._session.get(UserPenalty, penalty_id)
        if not row:
            return False
        row.status = status.value
        if status == PenaltyStatus.REVOKED:
            row.revoked_at = datetime.now(timezone.utc)
        await self._session.commit()
        return True

    async def list_by_app(self, app_id: str) -> list[dict[str, Any]]:
        from cgrc.models.user import UserPenalty

        stmt = select(UserPenalty).where(UserPenalty.app_id == app_id)
        result = await self._session.execute(stmt)
        return [self._to_dict(r) for r in result.scalars().all()]


_memory_penalty_store = MemoryPenaltyStore()


def get_memory_penalty_store() -> MemoryPenaltyStore:
    return _memory_penalty_store


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE
