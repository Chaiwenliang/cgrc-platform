"""Reviewer account persistence — CAP-15 (admin batch import, no self-registration)."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings
from cgrc.core.enums import ReviewerAccountStatus, ReviewerRole
from cgrc.models.platform import ReviewerAccount


class ReviewerStore(ABC):
    @abstractmethod
    async def create(
        self,
        *,
        reviewer_id: str,
        display_name: str,
        role: str = ReviewerRole.REVIEWER.value,
        app_ids: list[str] | None = None,
        permissions: list[str] | None = None,
        queue_keys: list[str] | None = None,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def batch_upsert(self, items: list[dict[str, Any]], *, replace: bool = False) -> dict[str, Any]:
        ...

    @abstractmethod
    async def get_by_id(self, record_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def get_by_reviewer_id(self, reviewer_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def list_reviewers(
        self,
        *,
        app_id: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def update(
        self,
        record_id: str,
        *,
        display_name: str | None = None,
        role: str | None = None,
        app_ids: list[str] | None = None,
        permissions: list[str] | None = None,
        queue_keys: list[str] | None = None,
        status: str | None = None,
    ) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def delete(self, record_id: str) -> bool:
        ...


class MemoryReviewerStore(ReviewerStore):
    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}

    def clear(self) -> None:
        self._items.clear()

    async def create(
        self,
        *,
        reviewer_id: str,
        display_name: str,
        role: str = ReviewerRole.REVIEWER.value,
        app_ids: list[str] | None = None,
        permissions: list[str] | None = None,
        queue_keys: list[str] | None = None,
    ) -> dict[str, Any]:
        if await self.get_by_reviewer_id(reviewer_id):
            raise ValueError("reviewer_id already exists")
        record_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        record = {
            "id": record_id,
            "reviewer_id": reviewer_id,
            "display_name": display_name,
            "role": role,
            "app_ids": app_ids or [],
            "permissions": permissions or [],
            "queue_keys": queue_keys or [],
            "status": ReviewerAccountStatus.ACTIVE.value,
            "created_at": now,
            "updated_at": now,
        }
        self._items[record_id] = record
        return record

    async def batch_upsert(self, items: list[dict[str, Any]], *, replace: bool = False) -> dict[str, Any]:
        created = updated = skipped = 0
        for raw in items:
            reviewer_id = raw["reviewer_id"]
            existing = await self.get_by_reviewer_id(reviewer_id)
            if existing and not replace:
                skipped += 1
                continue
            if existing:
                await self.update(
                    existing["id"],
                    display_name=raw.get("display_name", existing["display_name"]),
                    role=raw.get("role", existing["role"]),
                    app_ids=raw.get("app_ids", existing["app_ids"]),
                    permissions=raw.get("permissions", existing.get("permissions")),
                    queue_keys=raw.get("queue_keys", existing.get("queue_keys")),
                    status=raw.get("status", existing["status"]),
                )
                updated += 1
            else:
                await self.create(
                    reviewer_id=reviewer_id,
                    display_name=raw["display_name"],
                    role=raw.get("role", ReviewerRole.REVIEWER.value),
                    app_ids=raw.get("app_ids", []),
                    permissions=raw.get("permissions", []),
                    queue_keys=raw.get("queue_keys", []),
                )
                created += 1
        return {"created": created, "updated": updated, "skipped": skipped}

    async def get_by_id(self, record_id: str) -> dict[str, Any] | None:
        return self._items.get(record_id)

    async def get_by_reviewer_id(self, reviewer_id: str) -> dict[str, Any] | None:
        for item in self._items.values():
            if item["reviewer_id"] == reviewer_id:
                return item
        return None

    async def list_reviewers(
        self,
        *,
        app_id: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        items = list(self._items.values())
        if status:
            items = [i for i in items if i["status"] == status]
        if app_id:
            items = [i for i in items if not i["app_ids"] or app_id in i["app_ids"]]
        return sorted(items, key=lambda x: x["reviewer_id"])

    async def update(
        self,
        record_id: str,
        *,
        display_name: str | None = None,
        role: str | None = None,
        app_ids: list[str] | None = None,
        permissions: list[str] | None = None,
        queue_keys: list[str] | None = None,
        status: str | None = None,
    ) -> dict[str, Any] | None:
        item = self._items.get(record_id)
        if not item:
            return None
        if display_name is not None:
            item["display_name"] = display_name
        if role is not None:
            item["role"] = role
        if app_ids is not None:
            item["app_ids"] = app_ids
        if permissions is not None:
            item["permissions"] = permissions
        if queue_keys is not None:
            item["queue_keys"] = queue_keys
        if status is not None:
            item["status"] = status
        item["updated_at"] = datetime.now(timezone.utc)
        return item

    async def delete(self, record_id: str) -> bool:
        return self._items.pop(record_id, None) is not None


class DatabaseReviewerStore(ReviewerStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_dict(self, row: ReviewerAccount) -> dict[str, Any]:
        return {
            "id": row.id,
            "reviewer_id": row.reviewer_id,
            "display_name": row.display_name,
            "role": row.role,
            "app_ids": list(row.app_ids or []),
            "permissions": list(row.permissions_json or []),
            "queue_keys": list(row.queue_keys_json or []),
            "status": row.status,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }

    async def create(
        self,
        *,
        reviewer_id: str,
        display_name: str,
        role: str = ReviewerRole.REVIEWER.value,
        app_ids: list[str] | None = None,
        permissions: list[str] | None = None,
        queue_keys: list[str] | None = None,
    ) -> dict[str, Any]:
        if await self.get_by_reviewer_id(reviewer_id):
            raise ValueError("reviewer_id already exists")
        record_id = str(uuid.uuid4())
        row = ReviewerAccount(
            id=record_id,
            reviewer_id=reviewer_id,
            display_name=display_name,
            role=role,
            app_ids=app_ids or [],
            permissions_json=permissions or [],
            queue_keys_json=queue_keys or [],
            status=ReviewerAccountStatus.ACTIVE.value,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def batch_upsert(self, items: list[dict[str, Any]], *, replace: bool = False) -> dict[str, Any]:
        created = updated = skipped = 0
        for raw in items:
            reviewer_id = raw["reviewer_id"]
            existing = await self.get_by_reviewer_id(reviewer_id)
            if existing and not replace:
                skipped += 1
                continue
            if existing:
                row = await self._session.get(ReviewerAccount, existing["id"])
                assert row is not None
                row.display_name = raw.get("display_name", row.display_name)
                row.role = raw.get("role", row.role)
                row.app_ids = raw.get("app_ids", row.app_ids)
                if raw.get("permissions") is not None:
                    row.permissions_json = raw["permissions"]
                if raw.get("queue_keys") is not None:
                    row.queue_keys_json = raw["queue_keys"]
                if raw.get("status"):
                    row.status = raw["status"]
                row.updated_at = datetime.now(timezone.utc)
                updated += 1
            else:
                record_id = str(uuid.uuid4())
                row = ReviewerAccount(
                    id=record_id,
                    reviewer_id=reviewer_id,
                    display_name=raw["display_name"],
                    role=raw.get("role", ReviewerRole.REVIEWER.value),
                    app_ids=raw.get("app_ids", []),
                    permissions_json=raw.get("permissions", []),
                    queue_keys_json=raw.get("queue_keys", []),
                    status=raw.get("status", ReviewerAccountStatus.ACTIVE.value),
                )
                self._session.add(row)
                created += 1
        await self._session.commit()
        return {"created": created, "updated": updated, "skipped": skipped}

    async def get_by_id(self, record_id: str) -> dict[str, Any] | None:
        row = await self._session.get(ReviewerAccount, record_id)
        return self._to_dict(row) if row else None

    async def get_by_reviewer_id(self, reviewer_id: str) -> dict[str, Any] | None:
        stmt = select(ReviewerAccount).where(ReviewerAccount.reviewer_id == reviewer_id)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return self._to_dict(row) if row else None

    async def list_reviewers(
        self,
        *,
        app_id: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        stmt = select(ReviewerAccount)
        if status:
            stmt = stmt.where(ReviewerAccount.status == status)
        stmt = stmt.order_by(ReviewerAccount.reviewer_id)
        result = await self._session.execute(stmt)
        items = [self._to_dict(r) for r in result.scalars().all()]
        if app_id:
            items = [i for i in items if not i["app_ids"] or app_id in i["app_ids"]]
        return items

    async def update(
        self,
        record_id: str,
        *,
        display_name: str | None = None,
        role: str | None = None,
        app_ids: list[str] | None = None,
        permissions: list[str] | None = None,
        queue_keys: list[str] | None = None,
        status: str | None = None,
    ) -> dict[str, Any] | None:
        row = await self._session.get(ReviewerAccount, record_id)
        if not row:
            return None
        if display_name is not None:
            row.display_name = display_name
        if role is not None:
            row.role = role
        if app_ids is not None:
            row.app_ids = app_ids
        if permissions is not None:
            row.permissions_json = permissions
        if queue_keys is not None:
            row.queue_keys_json = queue_keys
        if status is not None:
            row.status = status
        row.updated_at = datetime.now(timezone.utc)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def delete(self, record_id: str) -> bool:
        row = await self._session.get(ReviewerAccount, record_id)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.commit()
        return True


_memory_reviewer_store = MemoryReviewerStore()


def get_memory_reviewer_store() -> MemoryReviewerStore:
    return _memory_reviewer_store


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE
