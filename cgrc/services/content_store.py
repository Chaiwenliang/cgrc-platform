"""Content persistence: memory (test) or database (local/production)."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings
from cgrc.core.enums import GovernanceStatus, Scene
from cgrc.models.content import ContentItem
from cgrc.services.visibility import initial_visibility


class ContentStore(ABC):
    @abstractmethod
    async def get_by_idempotency(self, app_id: str, scene: Scene, biz_content_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def save_submit(
        self,
        *,
        app_id: str,
        scene: Scene,
        biz_content_id: str,
        author_user_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def resubmit(
        self,
        *,
        app_id: str,
        scene: Scene,
        biz_content_id: str,
        author_user_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def get_by_id(self, content_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def update_governance_status(self, content_id: str, status: GovernanceStatus) -> None:
        ...

    @abstractmethod
    async def apply_governance_decision(
        self,
        content_id: str,
        *,
        public_visibility: str,
        author_visibility: str,
        decision: str,
        hit_rule_id: str | None,
        policy_bundle: str | None = None,
        exposure_tier: str | None = None,
        exposure_weight: float | None = None,
        model_steps: list[dict[str, Any]] | None = None,
        governance_resolution: dict[str, Any] | None = None,
    ) -> None:
        ...

    @abstractmethod
    async def update_exposure(
        self,
        content_id: str,
        *,
        tier: str,
        weight: float,
        metrics: dict[str, Any],
    ) -> None:
        ...

    @abstractmethod
    async def list_by_app(self, app_id: str) -> list[dict[str, Any]]:
        ...


def _now_utc() -> datetime:
    return datetime.now(timezone.utc)


def _item_dict(
    *,
    content_id: str,
    app_id: str,
    scene: Scene,
    biz_content_id: str,
    author_user_id: str,
    payload: dict[str, Any],
    public_v: str,
    author_v: str,
    trace_id: str,
    version: int,
    governance_status: str,
    governance_decision: str | None = None,
    hit_rule_id: str | None = None,
    policy_bundle: str | None = None,
    exposure_tier: str | None = None,
    exposure_weight: float | None = None,
    metrics: dict[str, Any] | None = None,
    created_at: datetime | None = None,
    updated_at: datetime | None = None,
) -> dict[str, Any]:
    ts = created_at or _now_utc()
    return {
        "content_id": content_id,
        "app_id": app_id,
        "scene": scene.value,
        "biz_content_id": biz_content_id,
        "author_user_id": author_user_id,
        "public_visibility": public_v,
        "author_visibility": author_v,
        "trace_id": trace_id,
        "payload": payload,
        "version": version,
        "governance_status": governance_status,
        "governance_decision": governance_decision,
        "hit_rule_id": hit_rule_id,
        "policy_bundle": policy_bundle,
        "exposure_tier": exposure_tier,
        "exposure_weight": exposure_weight,
        "metrics": metrics or {},
        "created_at": ts,
        "updated_at": updated_at or ts,
    }


class MemoryContentStore(ContentStore):
    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}
        self._idempotency: dict[str, str] = {}

    def clear(self) -> None:
        self._items.clear()
        self._idempotency.clear()

    def _idem_key(self, app_id: str, scene: Scene, biz_content_id: str) -> str:
        return f"{app_id}:{scene}:{biz_content_id}"

    async def get_by_idempotency(self, app_id: str, scene: Scene, biz_content_id: str) -> dict[str, Any] | None:
        cid = self._idempotency.get(self._idem_key(app_id, scene, biz_content_id))
        return self._items.get(cid) if cid else None

    async def save_submit(
        self,
        *,
        app_id: str,
        scene: Scene,
        biz_content_id: str,
        author_user_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        content_id = str(uuid.uuid4())
        trace_id = str(uuid.uuid4())
        public_v, author_v = initial_visibility(scene)
        item = _item_dict(
            content_id=content_id,
            app_id=app_id,
            scene=scene,
            biz_content_id=biz_content_id,
            author_user_id=author_user_id,
            payload=payload,
            public_v=public_v.value,
            author_v=author_v.value,
            trace_id=trace_id,
            version=1,
            governance_status=GovernanceStatus.PENDING.value,
        )
        self._items[content_id] = item
        self._idempotency[self._idem_key(app_id, scene, biz_content_id)] = content_id
        return item

    async def resubmit(
        self,
        *,
        app_id: str,
        scene: Scene,
        biz_content_id: str,
        author_user_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        existing = await self.get_by_idempotency(app_id, scene, biz_content_id)
        if not existing:
            raise KeyError("content not found for resubmit")
        public_v, author_v = initial_visibility(scene)
        trace_id = str(uuid.uuid4())
        version = int(existing.get("version", 1)) + 1
        updated = _item_dict(
            content_id=existing["content_id"],
            app_id=app_id,
            scene=scene,
            biz_content_id=biz_content_id,
            author_user_id=author_user_id,
            payload=payload,
            public_v=public_v.value,
            author_v=author_v.value,
            trace_id=trace_id,
            version=version,
            governance_status=GovernanceStatus.PENDING.value,
            created_at=existing.get("created_at"),
        )
        self._items[existing["content_id"]] = updated
        return updated

    async def update_governance_status(self, content_id: str, status: GovernanceStatus) -> None:
        item = self._items.get(content_id)
        if item:
            item["governance_status"] = status.value
            item["updated_at"] = _now_utc()

    async def apply_governance_decision(
        self,
        content_id: str,
        *,
        public_visibility: str,
        author_visibility: str,
        decision: str,
        hit_rule_id: str | None,
        policy_bundle: str | None = None,
        exposure_tier: str | None = None,
        exposure_weight: float | None = None,
        model_steps: list[dict[str, Any]] | None = None,
        governance_resolution: dict[str, Any] | None = None,
    ) -> None:
        item = self._items.get(content_id)
        if item:
            item["public_visibility"] = public_visibility
            item["author_visibility"] = author_visibility
            item["governance_decision"] = decision
            item["hit_rule_id"] = hit_rule_id
            item["policy_bundle"] = policy_bundle
            item["exposure_tier"] = exposure_tier
            item["exposure_weight"] = exposure_weight
            if model_steps is not None or governance_resolution is not None:
                payload = dict(item.get("payload") or {})
                meta = dict(payload.get("_governance_meta") or {})
                if model_steps is not None:
                    meta["model_steps"] = model_steps
                if governance_resolution is not None:
                    meta["governance_resolution"] = governance_resolution
                payload["_governance_meta"] = meta
                item["payload"] = payload
            item["updated_at"] = _now_utc()

    async def update_exposure(
        self,
        content_id: str,
        *,
        tier: str,
        weight: float,
        metrics: dict[str, Any],
    ) -> None:
        item = self._items.get(content_id)
        if item:
            item["exposure_tier"] = tier
            item["exposure_weight"] = weight
            item["metrics"] = metrics
            if tier == "L_neg_demote":
                item["public_visibility"] = "demoted"
            item["updated_at"] = _now_utc()

    async def get_by_id(self, content_id: str) -> dict[str, Any] | None:
        return self._items.get(content_id)

    async def list_by_app(self, app_id: str) -> list[dict[str, Any]]:
        return [item for item in self._items.values() if item["app_id"] == app_id]


class DatabaseContentStore(ContentStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_dict(self, row: ContentItem) -> dict[str, Any]:
        return {
            "content_id": row.id,
            "app_id": row.app_id,
            "scene": row.scene,
            "biz_content_id": row.biz_content_id,
            "author_user_id": row.author_user_id,
            "public_visibility": row.public_visibility,
            "author_visibility": row.author_visibility,
            "trace_id": row.trace_id,
            "payload": row.payload_json,
            "version": row.version,
            "governance_status": row.governance_status,
            "governance_decision": row.governance_decision,
            "hit_rule_id": row.hit_rule_id,
            "policy_bundle": row.policy_bundle,
            "exposure_tier": row.exposure_tier,
            "exposure_weight": row.exposure_weight,
            "metrics": row.metrics_json or {},
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }

    async def _get_row(self, app_id: str, scene: Scene, biz_content_id: str) -> ContentItem | None:
        stmt = select(ContentItem).where(
            ContentItem.app_id == app_id,
            ContentItem.scene == scene.value,
            ContentItem.biz_content_id == biz_content_id,
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_idempotency(self, app_id: str, scene: Scene, biz_content_id: str) -> dict[str, Any] | None:
        row = await self._get_row(app_id, scene, biz_content_id)
        return self._to_dict(row) if row else None

    async def save_submit(
        self,
        *,
        app_id: str,
        scene: Scene,
        biz_content_id: str,
        author_user_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        content_id = str(uuid.uuid4())
        trace_id = str(uuid.uuid4())
        public_v, author_v = initial_visibility(scene)
        row = ContentItem(
            id=content_id,
            app_id=app_id,
            scene=scene.value,
            biz_content_id=biz_content_id,
            author_user_id=author_user_id,
            payload_json=payload,
            public_visibility=public_v.value,
            author_visibility=author_v.value,
            trace_id=trace_id,
            version=1,
            governance_status=GovernanceStatus.PENDING.value,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def resubmit(
        self,
        *,
        app_id: str,
        scene: Scene,
        biz_content_id: str,
        author_user_id: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        row = await self._get_row(app_id, scene, biz_content_id)
        if not row:
            raise KeyError("content not found for resubmit")
        public_v, author_v = initial_visibility(scene)
        row.payload_json = payload
        row.author_user_id = author_user_id
        row.public_visibility = public_v.value
        row.author_visibility = author_v.value
        row.trace_id = str(uuid.uuid4())
        row.version = row.version + 1
        row.governance_status = GovernanceStatus.PENDING.value
        row.governance_decision = None
        row.hit_rule_id = None
        row.policy_bundle = None
        row.exposure_tier = None
        row.exposure_weight = None
        row.metrics_json = {}
        row.updated_at = datetime.now(timezone.utc)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def update_governance_status(self, content_id: str, status: GovernanceStatus) -> None:
        row = await self._session.get(ContentItem, content_id)
        if row:
            row.governance_status = status.value
            row.updated_at = datetime.now(timezone.utc)
            await self._session.commit()

    async def apply_governance_decision(
        self,
        content_id: str,
        *,
        public_visibility: str,
        author_visibility: str,
        decision: str,
        hit_rule_id: str | None,
        policy_bundle: str | None = None,
        exposure_tier: str | None = None,
        exposure_weight: float | None = None,
        model_steps: list[dict[str, Any]] | None = None,
        governance_resolution: dict[str, Any] | None = None,
    ) -> None:
        row = await self._session.get(ContentItem, content_id)
        if row:
            row.public_visibility = public_visibility
            row.author_visibility = author_visibility
            row.governance_decision = decision
            row.hit_rule_id = hit_rule_id
            row.policy_bundle = policy_bundle
            row.exposure_tier = exposure_tier
            row.exposure_weight = exposure_weight
            if model_steps is not None or governance_resolution is not None:
                payload = dict(row.payload_json or {})
                meta = dict(payload.get("_governance_meta") or {})
                if model_steps is not None:
                    meta["model_steps"] = model_steps
                if governance_resolution is not None:
                    meta["governance_resolution"] = governance_resolution
                payload["_governance_meta"] = meta
                row.payload_json = payload
            row.updated_at = datetime.now(timezone.utc)
            await self._session.commit()

    async def update_exposure(
        self,
        content_id: str,
        *,
        tier: str,
        weight: float,
        metrics: dict[str, Any],
    ) -> None:
        row = await self._session.get(ContentItem, content_id)
        if row:
            row.exposure_tier = tier
            row.exposure_weight = weight
            row.metrics_json = metrics
            if tier == "L_neg_demote":
                row.public_visibility = "demoted"
            row.updated_at = datetime.now(timezone.utc)
            await self._session.commit()

    async def get_by_id(self, content_id: str) -> dict[str, Any] | None:
        row = await self._session.get(ContentItem, content_id)
        return self._to_dict(row) if row else None

    async def list_by_app(self, app_id: str) -> list[dict[str, Any]]:
        stmt = select(ContentItem).where(ContentItem.app_id == app_id)
        result = await self._session.execute(stmt)
        return [self._to_dict(r) for r in result.scalars().all()]


_memory_store = MemoryContentStore()


def get_memory_store() -> MemoryContentStore:
    return _memory_store


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE
