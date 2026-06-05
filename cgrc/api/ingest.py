from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from cgrc.core.enums import Scene
from cgrc.services.content_store import DatabaseContentStore, get_memory_store, use_database_backend
from cgrc.services.governance_queue import schedule_governance
from cgrc.services.penalty_store import DatabasePenaltyStore, get_memory_penalty_store

router = APIRouter()


class ContentPayload(BaseModel):
    text: str = ""
    images: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ContentContext(BaseModel):
    user_id: str
    ip: str | None = None
    channel: str | None = None
    user_profile: dict[str, Any] | None = None


class ContentSubmitRequest(BaseModel):
    request_id: str
    app_id: str
    scene: Scene
    biz_content_id: str
    content: ContentPayload
    context: ContentContext


class ContentResubmitRequest(BaseModel):
    request_id: str
    app_id: str
    scene: Scene
    biz_content_id: str
    content: ContentPayload
    context: ContentContext


class ContentSubmitResponse(BaseModel):
    request_id: str
    content_id: str
    accepted: bool
    public_visibility: str
    author_visibility: str
    trace_id: str
    version: int
    governance_status: str
    storage: str


async def _get_store() -> AsyncGenerator:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseContentStore(session)
    else:
        yield get_memory_store()


async def _get_penalty_store() -> AsyncGenerator:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabasePenaltyStore(session)
    else:
        yield get_memory_penalty_store()


def _response(body_request_id: str, item: dict[str, Any]) -> ContentSubmitResponse:
    return ContentSubmitResponse(
        request_id=body_request_id,
        content_id=item["content_id"],
        accepted=True,
        public_visibility=item["public_visibility"],
        author_visibility=item["author_visibility"],
        trace_id=item["trace_id"],
        version=item.get("version", 1),
        governance_status=item.get("governance_status", "pending"),
        storage=get_settings_backend_label(),
    )


async def _ensure_can_submit(app_id: str, user_id: str, scene: Scene, penalty_store) -> None:
    allowed, reason = await penalty_store.check_can_submit(app_id, user_id, scene)
    if not allowed:
        raise HTTPException(status_code=403, detail={"code": reason, "message": "user restricted"})


@router.post("/content/submit", response_model=ContentSubmitResponse)
async def submit_content(
    body: ContentSubmitRequest,
    store=Depends(_get_store),
    penalty_store=Depends(_get_penalty_store),
):
    existing = await store.get_by_idempotency(body.app_id, body.scene, body.biz_content_id)
    if existing:
        return _response(body.request_id, existing)

    await _ensure_can_submit(body.app_id, body.context.user_id, body.scene, penalty_store)

    item = await store.save_submit(
        app_id=body.app_id,
        scene=body.scene,
        biz_content_id=body.biz_content_id,
        author_user_id=body.context.user_id,
        payload=_payload_with_context_profile(body.content, body.context),
    )
    schedule_governance(item["content_id"])
    return _response(body.request_id, item)


@router.post("/content/resubmit", response_model=ContentSubmitResponse)
async def resubmit_content(
    body: ContentResubmitRequest,
    store=Depends(_get_store),
    penalty_store=Depends(_get_penalty_store),
):
    await _ensure_can_submit(body.app_id, body.context.user_id, body.scene, penalty_store)
    try:
        item = await store.resubmit(
            app_id=body.app_id,
            scene=body.scene,
            biz_content_id=body.biz_content_id,
            author_user_id=body.context.user_id,
            payload=_payload_with_context_profile(body.content, body.context),
        )
    except KeyError:
        raise HTTPException(status_code=404, detail="content not found for resubmit")
    schedule_governance(item["content_id"])
    return _response(body.request_id, item)


def get_settings_backend_label() -> str:
    return "database" if use_database_backend() else "memory"


def _payload_with_context_profile(content: ContentPayload, context: ContentContext) -> dict[str, Any]:
    payload = content.model_dump()
    if not context.user_profile:
        return payload
    metadata = payload.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}
    if not metadata.get("user_profile"):
        metadata = {**metadata, "user_profile": context.user_profile}
        payload["metadata"] = metadata
    return payload
