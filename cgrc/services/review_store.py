"""Human review queue persistence — CAP-09."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings
from cgrc.core.enums import ReviewStatus


OPEN_STATUSES = {ReviewStatus.PENDING.value, ReviewStatus.IN_PROGRESS.value}


class ReviewStore(ABC):
    @abstractmethod
    async def create_review(
        self,
        *,
        content_id: str,
        app_id: str,
        scene: str,
        hit_rule_id: str | None,
        policy_bundle: str | None,
        queue_key: str | None = None,
        model_hints: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def get_by_id(self, review_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def get_open_for_content(self, content_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def list_reviews(
        self,
        *,
        app_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def claim(self, review_id: str, reviewer_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def complete(
        self,
        review_id: str,
        *,
        status: ReviewStatus,
        reviewer_id: str,
        note: str | None = None,
    ) -> dict[str, Any] | None:
        ...


class MemoryReviewStore(ReviewStore):
    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}

    def clear(self) -> None:
        self._items.clear()

    async def create_review(
        self,
        *,
        content_id: str,
        app_id: str,
        scene: str,
        hit_rule_id: str | None,
        policy_bundle: str | None,
        queue_key: str | None = None,
        model_hints: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        review_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        record = {
            "id": review_id,
            "content_id": content_id,
            "app_id": app_id,
            "scene": scene,
            "status": ReviewStatus.PENDING.value,
            "hit_rule_id": hit_rule_id,
            "policy_bundle": policy_bundle,
            "queue_key": queue_key,
            "model_hints": model_hints,
            "assignee_id": None,
            "reviewer_note": None,
            "created_at": now,
            "updated_at": now,
            "decided_at": None,
        }
        self._items[review_id] = record
        return record

    async def get_by_id(self, review_id: str) -> dict[str, Any] | None:
        return self._items.get(review_id)

    async def get_open_for_content(self, content_id: str) -> dict[str, Any] | None:
        for item in self._items.values():
            if item["content_id"] == content_id and item["status"] in OPEN_STATUSES:
                return item
        return None

    async def list_reviews(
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
        return items[:limit]

    async def claim(self, review_id: str, reviewer_id: str) -> dict[str, Any] | None:
        item = self._items.get(review_id)
        if not item or item["status"] != ReviewStatus.PENDING.value:
            return None
        item["status"] = ReviewStatus.IN_PROGRESS.value
        item["assignee_id"] = reviewer_id
        item["updated_at"] = datetime.now(timezone.utc)
        return item

    async def complete(
        self,
        review_id: str,
        *,
        status: ReviewStatus,
        reviewer_id: str,
        note: str | None = None,
    ) -> dict[str, Any] | None:
        item = self._items.get(review_id)
        if not item or item["status"] not in OPEN_STATUSES:
            return None
        now = datetime.now(timezone.utc)
        item["status"] = status.value
        item["assignee_id"] = reviewer_id
        item["reviewer_note"] = note
        item["updated_at"] = now
        item["decided_at"] = now
        return item


class DatabaseReviewStore(ReviewStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_dict(self, row) -> dict[str, Any]:
        from cgrc.models.review import ContentReview

        assert isinstance(row, ContentReview)
        return {
            "id": row.id,
            "content_id": row.content_id,
            "app_id": row.app_id,
            "scene": row.scene,
            "status": row.status,
            "hit_rule_id": row.hit_rule_id,
            "policy_bundle": row.policy_bundle,
            "queue_key": getattr(row, "queue_key", None),
            "model_hints": getattr(row, "model_hints_json", None),
            "assignee_id": row.assignee_id,
            "reviewer_note": row.reviewer_note,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
            "decided_at": row.decided_at,
        }

    async def create_review(
        self,
        *,
        content_id: str,
        app_id: str,
        scene: str,
        hit_rule_id: str | None,
        policy_bundle: str | None,
        queue_key: str | None = None,
        model_hints: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        from cgrc.models.review import ContentReview

        row = ContentReview(
            id=str(uuid.uuid4()),
            content_id=content_id,
            app_id=app_id,
            scene=scene,
            status=ReviewStatus.PENDING.value,
            hit_rule_id=hit_rule_id,
            policy_bundle=policy_bundle,
            queue_key=queue_key,
            model_hints_json=model_hints,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def get_by_id(self, review_id: str) -> dict[str, Any] | None:
        from cgrc.models.review import ContentReview

        row = await self._session.get(ContentReview, review_id)
        return self._to_dict(row) if row else None

    async def get_open_for_content(self, content_id: str) -> dict[str, Any] | None:
        from cgrc.models.review import ContentReview

        stmt = select(ContentReview).where(
            ContentReview.content_id == content_id,
            ContentReview.status.in_(OPEN_STATUSES),
        )
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return self._to_dict(row) if row else None

    async def list_reviews(
        self,
        *,
        app_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        from cgrc.models.review import ContentReview

        stmt = select(ContentReview).order_by(ContentReview.created_at).limit(limit)
        if app_id:
            stmt = stmt.where(ContentReview.app_id == app_id)
        if status:
            stmt = stmt.where(ContentReview.status == status)
        result = await self._session.execute(stmt)
        return [self._to_dict(r) for r in result.scalars().all()]

    async def claim(self, review_id: str, reviewer_id: str) -> dict[str, Any] | None:
        from cgrc.models.review import ContentReview

        row = await self._session.get(ContentReview, review_id)
        if not row or row.status != ReviewStatus.PENDING.value:
            return None
        row.status = ReviewStatus.IN_PROGRESS.value
        row.assignee_id = reviewer_id
        row.updated_at = datetime.now(timezone.utc)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def complete(
        self,
        review_id: str,
        *,
        status: ReviewStatus,
        reviewer_id: str,
        note: str | None = None,
    ) -> dict[str, Any] | None:
        from cgrc.models.review import ContentReview

        row = await self._session.get(ContentReview, review_id)
        if not row or row.status not in OPEN_STATUSES:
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


_memory_review_store = MemoryReviewStore()


def get_memory_review_store() -> MemoryReviewStore:
    return _memory_review_store


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE
