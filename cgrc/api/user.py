"""User restrictions and penalty APIs — CAP-05."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from cgrc.core.enums import PenaltyAction
from cgrc.services.penalty_store import DatabasePenaltyStore, get_memory_penalty_store, use_database_backend
from cgrc.services.tag_store import DatabaseTagStore, get_memory_tag_store
from cgrc.services.webhook_service import fire_webhook_event

router = APIRouter()


async def _get_penalty_store() -> AsyncGenerator:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabasePenaltyStore(session)
    else:
        yield get_memory_penalty_store()


async def _get_tag_store() -> AsyncGenerator:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseTagStore(session)
    else:
        yield get_memory_tag_store()


class ApplyPenaltyRequest(BaseModel):
    app_id: str
    action: PenaltyAction
    reason_code: str | None = None
    source: str = "manual"
    duration_sec: int | None = Field(default=None, ge=1)


class PenaltyResponse(BaseModel):
    id: str
    app_id: str
    user_id: str
    action: str
    status: str
    reason_code: str | None
    source: str
    expires_at: datetime | None


@router.get("/user/{user_id}/restrictions")
async def get_restrictions(
    user_id: str,
    app_id: str = Query(..., description="业务 App ID"),
    store=Depends(_get_penalty_store),
):
    payload = await store.get_restrictions(app_id, user_id)
    return {"user_id": user_id, "app_id": app_id, **payload}


@router.get("/user/{user_id}/penalties")
async def list_penalties(
    user_id: str,
    app_id: str = Query(...),
    store=Depends(_get_penalty_store),
):
    records = await store.list_penalties(app_id, user_id)
    return {"user_id": user_id, "app_id": app_id, "items": records}


@router.post("/user/{user_id}/penalties", response_model=PenaltyResponse)
async def apply_penalty(
    user_id: str,
    body: ApplyPenaltyRequest,
    store=Depends(_get_penalty_store),
):
    record = await store.apply_penalty(
        app_id=body.app_id,
        user_id=user_id,
        action=body.action,
        reason_code=body.reason_code,
        source=body.source,
        duration_sec=body.duration_sec,
    )
    fire_webhook_event(
        body.app_id,
        "user.penalty_changed",
        {
            "user_id": user_id,
            "penalty_id": record["id"],
            "action": record["action"],
            "status": record["status"],
            "reason_code": record.get("reason_code"),
        },
    )
    return PenaltyResponse(
        id=record["id"],
        app_id=record["app_id"],
        user_id=record["user_id"],
        action=record["action"],
        status=record["status"],
        reason_code=record.get("reason_code"),
        source=record["source"],
        expires_at=record.get("expires_at"),
    )


@router.delete("/user/{user_id}/penalties/{penalty_id}")
async def revoke_penalty(
    user_id: str,
    penalty_id: str,
    store=Depends(_get_penalty_store),
):
    penalty = await store.get_penalty(penalty_id)
    ok = await store.revoke_penalty(penalty_id)
    if not ok:
        raise HTTPException(status_code=404, detail="penalty not found or already revoked")
    if penalty:
        fire_webhook_event(
            penalty["app_id"],
            "user.penalty_changed",
            {
                "user_id": user_id,
                "penalty_id": penalty_id,
                "action": penalty["action"],
                "status": "revoked",
                "reason_code": penalty.get("reason_code"),
            },
        )
    return {"user_id": user_id, "penalty_id": penalty_id, "status": "revoked"}


class AddTagRequest(BaseModel):
    app_id: str
    tag_code: str
    source: str = "manual"


@router.get("/user/{user_id}/tags")
async def list_tags(
    user_id: str,
    app_id: str = Query(...),
    store=Depends(_get_tag_store),
):
    tags = await store.list_tags(app_id, user_id)
    return {"user_id": user_id, "app_id": app_id, "tags": tags}


@router.post("/user/{user_id}/tags")
async def add_tag(
    user_id: str,
    body: AddTagRequest,
    store=Depends(_get_tag_store),
):
    record = await store.add_tag(
        app_id=body.app_id,
        user_id=user_id,
        tag_code=body.tag_code,
        source=body.source,
    )
    return record


@router.delete("/user/{user_id}/tags/{tag_code}")
async def remove_tag(
    user_id: str,
    tag_code: str,
    app_id: str = Query(...),
    store=Depends(_get_tag_store),
):
    ok = await store.remove_tag(app_id, user_id, tag_code)
    if not ok:
        raise HTTPException(status_code=404, detail="tag not found")
    return {"user_id": user_id, "app_id": app_id, "tag_code": tag_code, "status": "removed"}
