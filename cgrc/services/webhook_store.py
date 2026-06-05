"""Webhook subscription and delivery persistence — CAP-11."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings


class WebhookStore(ABC):
    @abstractmethod
    async def upsert_subscription(
        self,
        *,
        app_id: str,
        url: str,
        secret: str,
        events: list[str],
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def create_subscription(
        self,
        *,
        app_id: str,
        url: str,
        secret: str,
        events: list[str],
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def list_subscriptions(self, app_id: str) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def get_subscription(self, subscription_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def delete_subscription(self, subscription_id: str) -> bool:
        ...

    @abstractmethod
    async def create_delivery(
        self,
        *,
        subscription_id: str,
        app_id: str,
        event_type: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def get_delivery(self, delivery_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def list_deliveries(
        self,
        *,
        app_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def update_delivery(
        self,
        delivery_id: str,
        *,
        status: str,
        attempts: int,
        last_error: str | None = None,
    ) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def list_subscriptions_for_event(self, app_id: str, event_type: str) -> list[dict[str, Any]]:
        ...


class MemoryWebhookStore(WebhookStore):
    def __init__(self) -> None:
        self._subscriptions: dict[str, dict[str, Any]] = {}
        self._deliveries: dict[str, dict[str, Any]] = {}
        self.captured_events: list[dict[str, Any]] = []

    def clear(self) -> None:
        self._subscriptions.clear()
        self._deliveries.clear()
        self.captured_events.clear()

    async def upsert_subscription(
        self,
        *,
        app_id: str,
        url: str,
        secret: str,
        events: list[str],
    ) -> dict[str, Any]:
        for sub in self._subscriptions.values():
            if sub["app_id"] == app_id and sub["url"] == url:
                sub["secret"] = secret
                sub["events"] = events
                sub["enabled"] = True
                return sub
        return await self.create_subscription(app_id=app_id, url=url, secret=secret, events=events)

    async def create_subscription(
        self,
        *,
        app_id: str,
        url: str,
        secret: str,
        events: list[str],
    ) -> dict[str, Any]:
        sub_id = str(uuid.uuid4())
        record = {
            "id": sub_id,
            "app_id": app_id,
            "url": url,
            "secret": secret,
            "events": events,
            "enabled": True,
            "created_at": datetime.now(timezone.utc),
        }
        self._subscriptions[sub_id] = record
        return record

    async def list_subscriptions(self, app_id: str) -> list[dict[str, Any]]:
        return [s for s in self._subscriptions.values() if s["app_id"] == app_id]

    async def get_subscription(self, subscription_id: str) -> dict[str, Any] | None:
        return self._subscriptions.get(subscription_id)

    async def delete_subscription(self, subscription_id: str) -> bool:
        return self._subscriptions.pop(subscription_id, None) is not None

    async def create_delivery(
        self,
        *,
        subscription_id: str,
        app_id: str,
        event_type: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        delivery_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        record = {
            "id": delivery_id,
            "subscription_id": subscription_id,
            "app_id": app_id,
            "event_type": event_type,
            "payload_json": payload,
            "status": "pending",
            "attempts": 0,
            "last_error": None,
            "created_at": now,
            "updated_at": now,
        }
        self._deliveries[delivery_id] = record
        return record

    async def get_delivery(self, delivery_id: str) -> dict[str, Any] | None:
        return self._deliveries.get(delivery_id)

    async def list_deliveries(
        self,
        *,
        app_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        items = list(self._deliveries.values())
        if app_id:
            items = [i for i in items if i["app_id"] == app_id]
        if status:
            items = [i for i in items if i["status"] == status]
        items.sort(key=lambda i: i["created_at"])
        return items[:limit]

    async def update_delivery(
        self,
        delivery_id: str,
        *,
        status: str,
        attempts: int,
        last_error: str | None = None,
    ) -> dict[str, Any] | None:
        item = self._deliveries.get(delivery_id)
        if not item:
            return None
        item["status"] = status
        item["attempts"] = attempts
        item["last_error"] = last_error
        item["updated_at"] = datetime.now(timezone.utc)
        return item

    async def list_subscriptions_for_event(self, app_id: str, event_type: str) -> list[dict[str, Any]]:
        return [
            s
            for s in self._subscriptions.values()
            if s["app_id"] == app_id and s["enabled"] and event_type in s["events"]
        ]


class DatabaseWebhookStore(WebhookStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def upsert_subscription(
        self,
        *,
        app_id: str,
        url: str,
        secret: str,
        events: list[str],
    ) -> dict[str, Any]:
        from cgrc.models.webhook import WebhookSubscription

        stmt = select(WebhookSubscription).where(WebhookSubscription.app_id == app_id, WebhookSubscription.url == url)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        if row:
            row.secret = secret
            row.events = events
            row.enabled = True
            await self._session.commit()
            await self._session.refresh(row)
            return self._sub_dict(row)
        return await self.create_subscription(app_id=app_id, url=url, secret=secret, events=events)

    async def create_subscription(
        self,
        *,
        app_id: str,
        url: str,
        secret: str,
        events: list[str],
    ) -> dict[str, Any]:
        from cgrc.models.webhook import WebhookSubscription

        row = WebhookSubscription(
            id=str(uuid.uuid4()),
            app_id=app_id,
            url=url,
            secret=secret,
            events=events,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return self._sub_dict(row)

    async def list_subscriptions(self, app_id: str) -> list[dict[str, Any]]:
        from cgrc.models.webhook import WebhookSubscription

        stmt = select(WebhookSubscription).where(WebhookSubscription.app_id == app_id)
        result = await self._session.execute(stmt)
        return [self._sub_dict(r) for r in result.scalars().all()]

    async def get_subscription(self, subscription_id: str) -> dict[str, Any] | None:
        from cgrc.models.webhook import WebhookSubscription

        row = await self._session.get(WebhookSubscription, subscription_id)
        return self._sub_dict(row) if row else None

    async def delete_subscription(self, subscription_id: str) -> bool:
        from cgrc.models.webhook import WebhookSubscription

        row = await self._session.get(WebhookSubscription, subscription_id)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.commit()
        return True

    async def create_delivery(
        self,
        *,
        subscription_id: str,
        app_id: str,
        event_type: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        from cgrc.models.webhook import WebhookDelivery

        row = WebhookDelivery(
            id=str(uuid.uuid4()),
            subscription_id=subscription_id,
            app_id=app_id,
            event_type=event_type,
            payload_json=payload,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return self._delivery_dict(row)

    async def get_delivery(self, delivery_id: str) -> dict[str, Any] | None:
        from cgrc.models.webhook import WebhookDelivery

        row = await self._session.get(WebhookDelivery, delivery_id)
        return self._delivery_dict(row) if row else None

    async def list_deliveries(
        self,
        *,
        app_id: str | None = None,
        status: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        from cgrc.models.webhook import WebhookDelivery

        stmt = select(WebhookDelivery).order_by(WebhookDelivery.created_at).limit(limit)
        if app_id:
            stmt = stmt.where(WebhookDelivery.app_id == app_id)
        if status:
            stmt = stmt.where(WebhookDelivery.status == status)
        result = await self._session.execute(stmt)
        return [self._delivery_dict(r) for r in result.scalars().all()]

    async def update_delivery(
        self,
        delivery_id: str,
        *,
        status: str,
        attempts: int,
        last_error: str | None = None,
    ) -> dict[str, Any] | None:
        from cgrc.models.webhook import WebhookDelivery

        row = await self._session.get(WebhookDelivery, delivery_id)
        if not row:
            return None
        row.status = status
        row.attempts = attempts
        row.last_error = last_error
        row.updated_at = datetime.now(timezone.utc)
        await self._session.commit()
        await self._session.refresh(row)
        return self._delivery_dict(row)

    async def list_subscriptions_for_event(self, app_id: str, event_type: str) -> list[dict[str, Any]]:
        subs = await self.list_subscriptions(app_id)
        return [s for s in subs if s["enabled"] and event_type in s["events"]]

    @staticmethod
    def _sub_dict(row) -> dict[str, Any]:
        from cgrc.models.webhook import WebhookSubscription

        assert isinstance(row, WebhookSubscription)
        return {
            "id": row.id,
            "app_id": row.app_id,
            "url": row.url,
            "secret": row.secret,
            "events": row.events,
            "enabled": row.enabled,
            "created_at": row.created_at,
        }

    @staticmethod
    def _delivery_dict(row) -> dict[str, Any]:
        from cgrc.models.webhook import WebhookDelivery

        assert isinstance(row, WebhookDelivery)
        return {
            "id": row.id,
            "subscription_id": row.subscription_id,
            "app_id": row.app_id,
            "event_type": row.event_type,
            "payload_json": row.payload_json,
            "status": row.status,
            "attempts": row.attempts,
            "last_error": row.last_error,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }


_memory_webhook_store = MemoryWebhookStore()


def get_memory_webhook_store() -> MemoryWebhookStore:
    return _memory_webhook_store


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE
