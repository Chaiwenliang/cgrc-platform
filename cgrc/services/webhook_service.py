"""Webhook emit, deliver, retry — CAP-11."""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Any, AsyncGenerator

import httpx

from cgrc.services.webhook_store import DatabaseWebhookStore, WebhookStore, get_memory_webhook_store, use_database_backend

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_DELAYS_SEC = (0.0, 0.05, 0.1)

SUPPORTED_EVENTS = {
    "content.governance_completed",
    "content.disposition_notify",
    "content.exposure_changed",
    "user.penalty_changed",
    "appeal.status_changed",
    "review.task_created",
}


@asynccontextmanager
async def open_webhook_store() -> AsyncGenerator[WebhookStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseWebhookStore(session)
    else:
        yield get_memory_webhook_store()


def sign_payload(secret: str, body: bytes) -> str:
    digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def build_event_payload(*, app_id: str, event_type: str, data: dict[str, Any]) -> dict[str, Any]:
    return {
        "event_id": str(uuid.uuid4()),
        "event_type": event_type,
        "app_id": app_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "data": data,
    }


async def _deliver_once(store: WebhookStore, subscription: dict[str, Any], delivery: dict[str, Any]) -> tuple[bool, str | None]:
    body = json.dumps(delivery["payload_json"], separators=(",", ":"), sort_keys=True).encode()
    headers = {
        "Content-Type": "application/json",
        "X-CGRC-Event": delivery["event_type"],
        "X-CGRC-Signature": sign_payload(subscription["secret"], body),
    }
    url = subscription["url"]
    if url.startswith("memory://"):
        get_memory_webhook_store().captured_events.append(
            {
                "url": url,
                "headers": headers,
                "payload": delivery["payload_json"],
            }
        )
        return True, None
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(url, content=body, headers=headers)
            if 200 <= resp.status_code < 300:
                return True, None
            return False, f"HTTP {resp.status_code}"
    except Exception as exc:
        return False, str(exc)


async def process_delivery(delivery_id: str, *, attempt: int = 1) -> None:
    async with open_webhook_store() as store:
        delivery = await store.get_delivery(delivery_id)
        if not delivery or delivery["status"] == "succeeded":
            return
        subscription = await store.get_subscription(delivery["subscription_id"])
        if not subscription:
            await store.update_delivery(delivery_id, status="failed", attempts=attempt, last_error="subscription missing")
            return

        ok, err = await _deliver_once(store, subscription, delivery)
        status = "succeeded" if ok else ("pending" if attempt < MAX_ATTEMPTS else "failed")
        await store.update_delivery(delivery_id, status=status, attempts=attempt, last_error=err)

        if not ok and attempt < MAX_ATTEMPTS:
            delay = RETRY_DELAYS_SEC[min(attempt, len(RETRY_DELAYS_SEC) - 1)]
            await asyncio.sleep(delay)
            await process_delivery(delivery_id, attempt=attempt + 1)


def schedule_delivery(delivery_id: str) -> None:
    asyncio.create_task(process_delivery(delivery_id))


async def emit_webhook_event(app_id: str, event_type: str, data: dict[str, Any]) -> None:
    if event_type not in SUPPORTED_EVENTS:
        logger.warning("unsupported webhook event %s", event_type)
        return
    payload = build_event_payload(app_id=app_id, event_type=event_type, data=data)
    async with open_webhook_store() as store:
        subs = await store.list_subscriptions_for_event(app_id, event_type)
        for sub in subs:
            delivery = await store.create_delivery(
                subscription_id=sub["id"],
                app_id=app_id,
                event_type=event_type,
                payload=payload,
            )
            schedule_delivery(delivery["id"])


def fire_webhook_event(app_id: str, event_type: str, data: dict[str, Any]) -> None:
    asyncio.create_task(emit_webhook_event(app_id, event_type, data))


async def retry_delivery(delivery_id: str) -> dict[str, Any]:
    async with open_webhook_store() as store:
        delivery = await store.get_delivery(delivery_id)
        if not delivery:
            raise KeyError("delivery not found")
        if delivery["status"] == "succeeded":
            raise ValueError("delivery already succeeded")
        await store.update_delivery(delivery_id, status="pending", attempts=0, last_error=None)
    await process_delivery(delivery_id, attempt=1)
    async with open_webhook_store() as store:
        updated = await store.get_delivery(delivery_id)
        if not updated:
            raise KeyError("delivery not found")
        return updated
