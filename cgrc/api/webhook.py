"""Webhook subscription and delivery APIs — CAP-11."""

from __future__ import annotations

from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from cgrc.services.webhook_service import SUPPORTED_EVENTS, retry_delivery
from cgrc.services.webhook_store import DatabaseWebhookStore, WebhookStore, get_memory_webhook_store, use_database_backend

router = APIRouter()


class CreateSubscriptionRequest(BaseModel):
    app_id: str
    url: str
    secret: str = Field(min_length=8)
    events: list[str] = Field(min_length=1)


class SubscriptionResponse(BaseModel):
    id: str
    app_id: str
    url: str
    events: list[str]
    enabled: bool


async def _get_store() -> AsyncGenerator[WebhookStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseWebhookStore(session)
    else:
        yield get_memory_webhook_store()


@router.get("/webhooks/events")
async def list_supported_events():
    return {"events": sorted(SUPPORTED_EVENTS)}


@router.post("/webhooks/subscriptions", response_model=SubscriptionResponse)
async def create_subscription(body: CreateSubscriptionRequest, store: WebhookStore = Depends(_get_store)):
    invalid = [e for e in body.events if e not in SUPPORTED_EVENTS]
    if invalid:
        raise HTTPException(status_code=400, detail=f"unsupported events: {invalid}")
    record = await store.create_subscription(
        app_id=body.app_id,
        url=body.url,
        secret=body.secret,
        events=body.events,
    )
    return SubscriptionResponse(
        id=record["id"],
        app_id=record["app_id"],
        url=record["url"],
        events=record["events"],
        enabled=record["enabled"],
    )


@router.get("/webhooks/subscriptions")
async def list_subscriptions(app_id: str = Query(...), store: WebhookStore = Depends(_get_store)):
    items = await store.list_subscriptions(app_id)
    return {
        "items": [
            SubscriptionResponse(
                id=i["id"],
                app_id=i["app_id"],
                url=i["url"],
                events=i["events"],
                enabled=i["enabled"],
            )
            for i in items
        ]
    }


@router.delete("/webhooks/subscriptions/{subscription_id}")
async def delete_subscription(subscription_id: str, store: WebhookStore = Depends(_get_store)):
    ok = await store.delete_subscription(subscription_id)
    if not ok:
        raise HTTPException(status_code=404, detail="subscription not found")
    return {"subscription_id": subscription_id, "status": "deleted"}


@router.get("/webhooks/deliveries")
async def list_deliveries(
    app_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    store: WebhookStore = Depends(_get_store),
):
    items = await store.list_deliveries(app_id=app_id, status=status, limit=limit)
    return {"items": items}


@router.post("/webhooks/deliveries/{delivery_id}/retry")
async def retry_delivery_task(delivery_id: str):
    try:
        result = await retry_delivery(delivery_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return result
