"""Appeal queue persistence — CAP-10."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings
from cgrc.core.enums import AppealStatus


OPEN_APPEAL_STATUSES = {
    AppealStatus.SUBMITTED.value,
    AppealStatus.MACHINE_REVIEWED.value,
    AppealStatus.PENDING_HUMAN.value,
}


def _flatten_appeal_extra(row: dict[str, Any]) -> dict[str, Any]:
    extra = row.get("extra_json") if isinstance(row.get("extra_json"), dict) else {}
    if not extra and isinstance(row.get("extra"), dict):
        extra = row["extra"]
    out = dict(row)
    for key in ("queue_key", "model_hints", "policy_bundle", "strategy_id"):
        if out.get(key) is None and extra.get(key) is not None:
            out[key] = extra[key]
    return out


class AppealStore(ABC):
    @abstractmethod
    async def create_appeal(
        self,
        *,
        app_id: str,
        user_id: str,
        appeal_type: str,
        target_id: str,
        reason: str,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def get_by_id(self, appeal_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def get_open_for_target(self, appeal_type: str, target_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def list_appeals(
        self,
        *,
        app_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def update_machine_result(
        self,
        appeal_id: str,
        *,
        recommendation: str,
        confidence: float,
        route: str,
        status: AppealStatus,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def claim(self, appeal_id: str, reviewer_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def complete(
        self,
        appeal_id: str,
        *,
        status: AppealStatus,
        reviewer_id: str,
        note: str | None = None,
    ) -> dict[str, Any] | None:
        ...


class MemoryAppealStore(AppealStore):
    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}

    def clear(self) -> None:
        self._items.clear()

    async def create_appeal(
        self,
        *,
        app_id: str,
        user_id: str,
        appeal_type: str,
        target_id: str,
        reason: str,
    ) -> dict[str, Any]:
        appeal_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        record = {
            "id": appeal_id,
            "app_id": app_id,
            "user_id": user_id,
            "appeal_type": appeal_type,
            "target_id": target_id,
            "reason": reason,
            "status": AppealStatus.SUBMITTED.value,
            "machine_recommendation": None,
            "machine_confidence": None,
            "machine_route": None,
            "assignee_id": None,
            "reviewer_note": None,
            "created_at": now,
            "updated_at": now,
            "decided_at": None,
            "extra_json": {},
        }
        self._items[appeal_id] = record
        return _flatten_appeal_extra(record)

    async def get_by_id(self, appeal_id: str) -> dict[str, Any] | None:
        item = self._items.get(appeal_id)
        return _flatten_appeal_extra(item) if item else None

    async def get_open_for_target(self, appeal_type: str, target_id: str) -> dict[str, Any] | None:
        for item in self._items.values():
            if (
                item["appeal_type"] == appeal_type
                and item["target_id"] == target_id
                and item["status"] in OPEN_APPEAL_STATUSES
            ):
                return item
        return None

    async def list_appeals(
        self,
        *,
        app_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        items = list(self._items.values())
        if app_id:
            items = [i for i in items if i["app_id"] == app_id]
        if status:
            items = [i for i in items if i["status"] == status]
        items.sort(key=lambda i: i["created_at"])
        return [_flatten_appeal_extra(i) for i in items[:limit]]

    async def update_machine_result(
        self,
        appeal_id: str,
        *,
        recommendation: str,
        confidence: float,
        route: str,
        status: AppealStatus,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        item = self._items.get(appeal_id)
        if not item:
            return None
        now = datetime.now(timezone.utc)
        item["machine_recommendation"] = recommendation
        item["machine_confidence"] = confidence
        item["machine_route"] = route
        item["status"] = status.value
        item["updated_at"] = now
        if extra:
            merged = dict(item.get("extra_json") or {})
            merged.update(extra)
            item["extra_json"] = merged
        if status == AppealStatus.REJECTED:
            item["decided_at"] = now
        return _flatten_appeal_extra(item)

    async def claim(self, appeal_id: str, reviewer_id: str) -> dict[str, Any] | None:
        item = self._items.get(appeal_id)
        if not item or item["status"] != AppealStatus.PENDING_HUMAN.value:
            return None
        item["assignee_id"] = reviewer_id
        item["updated_at"] = datetime.now(timezone.utc)
        return _flatten_appeal_extra(item)

    async def complete(
        self,
        appeal_id: str,
        *,
        status: AppealStatus,
        reviewer_id: str,
        note: str | None = None,
    ) -> dict[str, Any] | None:
        item = self._items.get(appeal_id)
        if not item or item["status"] not in {
            AppealStatus.PENDING_HUMAN.value,
            AppealStatus.REJECTED.value,
        }:
            if item and item["status"] == AppealStatus.REJECTED.value:
                return None
            if not item or item["status"] != AppealStatus.PENDING_HUMAN.value:
                return None
        if item["status"] == AppealStatus.REJECTED.value:
            return None
        now = datetime.now(timezone.utc)
        item["status"] = status.value
        item["assignee_id"] = reviewer_id
        item["reviewer_note"] = note
        item["updated_at"] = now
        item["decided_at"] = now
        return _flatten_appeal_extra(item)


class DatabaseAppealStore(AppealStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_dict(self, row) -> dict[str, Any]:
        from cgrc.models.appeal import Appeal

        assert isinstance(row, Appeal)
        return _flatten_appeal_extra(
            {
                "id": row.id,
                "app_id": row.app_id,
                "user_id": row.user_id,
                "appeal_type": row.appeal_type,
                "target_id": row.target_id,
                "reason": row.reason,
                "status": row.status,
                "machine_recommendation": row.machine_recommendation,
                "machine_confidence": row.machine_confidence,
                "machine_route": row.machine_route,
                "assignee_id": row.assignee_id,
                "reviewer_note": row.reviewer_note,
                "created_at": row.created_at,
                "updated_at": row.updated_at,
                "decided_at": row.decided_at,
                "extra_json": row.extra_json or {},
            }
        )

    async def create_appeal(
        self,
        *,
        app_id: str,
        user_id: str,
        appeal_type: str,
        target_id: str,
        reason: str,
    ) -> dict[str, Any]:
        from cgrc.models.appeal import Appeal

        row = Appeal(
            id=str(uuid.uuid4()),
            app_id=app_id,
            user_id=user_id,
            appeal_type=appeal_type,
            target_id=target_id,
            reason=reason,
            status=AppealStatus.SUBMITTED.value,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def get_by_id(self, appeal_id: str) -> dict[str, Any] | None:
        from cgrc.models.appeal import Appeal

        row = await self._session.get(Appeal, appeal_id)
        return self._to_dict(row) if row else None

    async def get_open_for_target(self, appeal_type: str, target_id: str) -> dict[str, Any] | None:
        from cgrc.models.appeal import Appeal

        stmt = select(Appeal).where(
            Appeal.appeal_type == appeal_type,
            Appeal.target_id == target_id,
            Appeal.status.in_(OPEN_APPEAL_STATUSES),
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return self._to_dict(row) if row else None

    async def list_appeals(
        self,
        *,
        app_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        from cgrc.models.appeal import Appeal

        stmt = select(Appeal).order_by(Appeal.created_at).limit(limit)
        if app_id:
            stmt = stmt.where(Appeal.app_id == app_id)
        if status:
            stmt = stmt.where(Appeal.status == status)
        result = await self._session.execute(stmt)
        return [self._to_dict(r) for r in result.scalars().all()]

    async def update_machine_result(
        self,
        appeal_id: str,
        *,
        recommendation: str,
        confidence: float,
        route: str,
        status: AppealStatus,
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        from cgrc.models.appeal import Appeal

        row = await self._session.get(Appeal, appeal_id)
        if not row:
            return None
        now = datetime.now(timezone.utc)
        row.machine_recommendation = recommendation
        row.machine_confidence = confidence
        row.machine_route = route
        row.status = status.value
        row.updated_at = now
        if extra:
            merged = dict(row.extra_json or {})
            merged.update(extra)
            row.extra_json = merged
        if status == AppealStatus.REJECTED:
            row.decided_at = now
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def claim(self, appeal_id: str, reviewer_id: str) -> dict[str, Any] | None:
        from cgrc.models.appeal import Appeal

        row = await self._session.get(Appeal, appeal_id)
        if not row or row.status != AppealStatus.PENDING_HUMAN.value:
            return None
        row.assignee_id = reviewer_id
        row.updated_at = datetime.now(timezone.utc)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def complete(
        self,
        appeal_id: str,
        *,
        status: AppealStatus,
        reviewer_id: str,
        note: str | None = None,
    ) -> dict[str, Any] | None:
        from cgrc.models.appeal import Appeal

        row = await self._session.get(Appeal, appeal_id)
        if not row or row.status != AppealStatus.PENDING_HUMAN.value:
            return None
        now = datetime.now(timezone.utc)
        row.status = status.value
        row.assignee_id = reviewer_id
        row.reviewer_note = note
        row.updated_at = now
        row.decided_at = now
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)


_memory_appeal_store = MemoryAppealStore()


def get_memory_appeal_store() -> MemoryAppealStore:
    return _memory_appeal_store


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE
