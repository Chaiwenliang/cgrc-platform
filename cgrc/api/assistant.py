"""Governance assistant API — CAP-29 (read-only consult)."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field

from cgrc.services.admin_permissions import assert_app_readable
from cgrc.services.assistant_service import assistant_capabilities, assistant_chat
from cgrc.services.content_model_service import load_app_integration
from cgrc.services.reviewer_store import DatabaseReviewerStore, ReviewerStore, get_memory_reviewer_store, use_database_backend

router = APIRouter()


class AssistantChatRequest(BaseModel):
    app_id: str = Field(min_length=1, max_length=64)
    message: str = Field(min_length=1, max_length=4000)
    session_id: str | None = Field(default=None, max_length=64)


class AssistantChatResponse(BaseModel):
    session_id: str
    reply: str
    suggested_steps: list[str]
    sources: list[dict[str, str]]
    tools_used: list[str]
    mode: str
    disclaimer: str
    available_tools: list[dict[str, str]]


async def _get_reviewer_store() -> AsyncGenerator[ReviewerStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseReviewerStore(session)
    else:
        yield get_memory_reviewer_store()


async def _resolve_operator(reviewer_store: ReviewerStore, operator_id: str | None) -> dict[str, Any] | None:
    if not operator_id:
        return None
    return await reviewer_store.get_by_reviewer_id(operator_id)


def _require_operator(operator: dict[str, Any] | None) -> dict[str, Any]:
    if not operator:
        raise HTTPException(status_code=401, detail="operator required (X-Operator-Id header)")
    if operator.get("status") != "active":
        raise HTTPException(status_code=403, detail="operator disabled")
    return operator


@router.get("/admin/assistant/capabilities")
async def get_assistant_capabilities(
    app_id: str | None = Query(default=None, description="Optional app for per-app LLM slot status"),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    integration = None
    if app_id:
        try:
            assert_app_readable(operator, app_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        integration = await load_app_integration(app_id)
    return assistant_capabilities(operator, integration=integration)


@router.post("/admin/assistant/chat", response_model=AssistantChatResponse)
async def post_assistant_chat(
    body: AssistantChatRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    try:
        result = await assistant_chat(
            operator=operator,
            app_id=body.app_id,
            message=body.message,
            session_id=body.session_id,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return AssistantChatResponse(**result)
