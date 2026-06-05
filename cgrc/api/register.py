"""Registration risk control APIs — CAP-08."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from cgrc.core.enums import RegistrationDecision
from cgrc.services.registration_service import check_registration, notify_registration
from cgrc.services.registration_store import (
    DatabaseRegistrationStore,
    get_memory_registration_store,
    use_database_backend,
)
from cgrc.services.tag_store import DatabaseTagStore, get_memory_tag_store

router = APIRouter()


class RegisterContext(BaseModel):
    ip: str | None = None
    phone_hash: str | None = None
    device_id: str | None = None
    channel: str | None = None


class RegisterCheckRequest(BaseModel):
    request_id: str
    app_id: str
    context: RegisterContext = Field(default_factory=RegisterContext)


class RegisterCheckResponse(BaseModel):
    decision: str
    hit_rule_id: str | None = None
    trace_id: str
    policy_bundle: str
    tags_on_notify: list[str] = Field(default_factory=list)


class RegisterNotifyRequest(BaseModel):
    request_id: str
    app_id: str
    user_id: str
    decision: RegistrationDecision
    context: RegisterContext = Field(default_factory=RegisterContext)
    tags_on_notify: list[str] = Field(default_factory=list)
    check_trace_id: str | None = None


class RegisterNotifyResponse(BaseModel):
    user_id: str
    app_id: str
    recorded: bool
    event_id: str
    applied_tags: list[str]
    policy_bundle: str


class BlocklistRequest(BaseModel):
    app_id: str
    kind: str
    value: str
    reason: str | None = None


async def _get_registration_store() -> AsyncGenerator:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseRegistrationStore(session)
    else:
        yield get_memory_registration_store()


async def _get_tag_store() -> AsyncGenerator:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseTagStore(session)
    else:
        yield get_memory_tag_store()


@router.post("/register/check", response_model=RegisterCheckResponse)
async def register_check(body: RegisterCheckRequest, store=Depends(_get_registration_store)):
    result = await check_registration(store, app_id=body.app_id, context=body.context.model_dump())
    return RegisterCheckResponse(**result)


@router.post("/register/notify", response_model=RegisterNotifyResponse)
async def register_notify(
    body: RegisterNotifyRequest,
    store=Depends(_get_registration_store),
    tag_store=Depends(_get_tag_store),
):
    try:
        result = await notify_registration(
            store,
            tag_store,
            app_id=body.app_id,
            user_id=body.user_id,
            context=body.context.model_dump(),
            decision=body.decision,
            tags_on_notify=body.tags_on_notify,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return RegisterNotifyResponse(**result)


@router.post("/register/blocklist")
async def add_blocklist(body: BlocklistRequest, store=Depends(_get_registration_store)):
    if body.kind not in ("ip", "phone_hash", "device_id"):
        raise HTTPException(status_code=400, detail="kind must be ip, phone_hash, or device_id")
    record = await store.add_blocklist(
        app_id=body.app_id,
        kind=body.kind,
        value=body.value,
        reason=body.reason,
    )
    return record
