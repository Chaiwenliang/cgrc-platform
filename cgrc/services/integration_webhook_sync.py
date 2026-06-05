"""Sync app integration_json to webhook subscriptions — CAP-17."""

from __future__ import annotations

from typing import Any

from cgrc.services.webhook_service import SUPPORTED_EVENTS, open_webhook_store


async def sync_integration_webhook(app_id: str, integration: dict[str, Any]) -> dict[str, Any] | None:
    url = str(integration.get("webhook_url") or "").strip()
    if not url:
        return None
    secret = str(integration.get("webhook_secret") or "change-me")
    raw_events = integration.get("callback_events") or []
    events = [e for e in raw_events if e in SUPPORTED_EVENTS]
    if not events:
        events = ["content.governance_completed"]
    async with open_webhook_store() as store:
        return await store.upsert_subscription(app_id=app_id, url=url, secret=secret, events=events)
