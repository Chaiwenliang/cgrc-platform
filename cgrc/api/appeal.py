"""Appeal queue APIs — CAP-10."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from cgrc.core.enums import AppealStatus, AppealType
from cgrc.services.appeal_service import decide_appeal, open_appeal_store, open_content_store, open_penalty_store, submit_appeal
from cgrc.services.appeal_store import AppealStore, DatabaseAppealStore, get_memory_appeal_store, use_database_backend
from cgrc.services.audit_service import record_operation
from cgrc.services.appeal_queue_service import list_appeal_queue_overview, list_appeals_for_queue, next_appeal_for_queue
from cgrc.services.appeal_context_snapshot import build_appeal_context_snapshot

router = APIRouter()


class CreateAppealRequest(BaseModel):
    request_id: str
    app_id: str
    user_id: str
    appeal_type: AppealType
    target_id: str
    reason: str = Field(min_length=1)


class AppealResponse(BaseModel):
    id: str
    app_id: str
    user_id: str
    appeal_type: str
    target_id: str
    reason: str
    status: str
    machine_recommendation: str | None = None
    machine_confidence: float | None = None
    machine_route: str | None = None
    assignee_id: str | None = None
    reviewer_note: str | None = None
    queue_key: str | None = None
    policy_bundle: str | None = None
    model_hints: dict | None = None
    created_at: str | None = None
    updated_at: str | None = None
    appeal_snapshot: dict[str, Any] | None = None


def _appeal_response(item: dict, *, appeal_snapshot: dict[str, Any] | None = None) -> AppealResponse:
    row = dict(item)
    for key in ("created_at", "updated_at"):
        val = row.get(key)
        if val is not None and hasattr(val, "isoformat"):
            row[key] = val.isoformat()
    allowed = set(AppealResponse.model_fields.keys())
    payload = {k: row.get(k) for k in allowed if k != "appeal_snapshot"}
    payload["appeal_snapshot"] = appeal_snapshot
    return AppealResponse(**payload)


async def _build_snapshot_for_appeal(appeal: dict) -> dict[str, Any] | None:
    try:
        async with open_appeal_store() as _a, open_penalty_store() as penalty_store, open_content_store() as content_store:
            from cgrc.services.tag_store import DatabaseTagStore, get_memory_tag_store, use_database_backend

            if use_database_backend():
                from cgrc.db.session import get_session_factory

                factory = get_session_factory()
                async with factory() as session:
                    tag_store = DatabaseTagStore(session)
                    return await build_appeal_context_snapshot(
                        appeal,
                        penalty_store=penalty_store,
                        content_store=content_store,
                        tag_store=tag_store,
                    )
            return await build_appeal_context_snapshot(
                appeal,
                penalty_store=penalty_store,
                content_store=content_store,
                tag_store=get_memory_tag_store(),
            )
    except (KeyError, ValueError):
        return None


class AppealClaimRequest(BaseModel):
    reviewer_id: str


class AppealDecideRequest(BaseModel):
    reviewer_id: str
    decision: Literal["approve", "reject"]
    note: str | None = None


class AppealDecideResponse(BaseModel):
    appeal_id: str
    status: str
    appeal_type: str
    target_id: str
    penalty_status: str | None = None
    public_visibility: str | None = None
    governance_decision: str | None = None


async def _get_appeal_store() -> AsyncGenerator[AppealStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseAppealStore(session)
    else:
        yield get_memory_appeal_store()


@router.post("/appeals", response_model=AppealResponse)
async def create_appeal(body: CreateAppealRequest):
    try:
        async with open_appeal_store() as appeal_store, open_penalty_store() as penalty_store, open_content_store() as content_store:
            result = await submit_appeal(
                appeal_store,
                penalty_store,
                content_store,
                app_id=body.app_id,
                user_id=body.user_id,
                appeal_type=body.appeal_type.value,
                target_id=body.target_id,
                reason=body.reason,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _appeal_response(result)


@router.get("/appeals/queues/overview")
async def get_appeal_queues_overview(
    app_id: str = Query(...),
    created_from: str | None = Query(default=None, description="创建时间起 YYYY-MM-DD 或 ISO"),
    created_to: str | None = Query(default=None, description="创建时间止 YYYY-MM-DD 或 ISO"),
):
    return await list_appeal_queue_overview(app_id, created_from=created_from, created_to=created_to)


@router.get("/appeals/queues/{queue_key}/next")
async def get_queue_next_appeal(
    queue_key: str,
    app_id: str = Query(...),
    reviewer_id: str = Query(..., description="当前审核员，用于认领与恢复进行中任务"),
    exclude_appeal_id: str | None = Query(default=None),
    auto_claim: bool = Query(default=True),
    store: AppealStore = Depends(_get_appeal_store),
):
    """推流取下一条待处理申诉：优先恢复本人已认领，否则 FIFO 认领待认领。"""
    try:
        body = await next_appeal_for_queue(
            app_id,
            queue_key,
            reviewer_id,
            store,
            exclude_appeal_id=exclude_appeal_id,
            auto_claim=auto_claim,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    task = body.get("task")
    if not task:
        return body

    snapshot = await _build_snapshot_for_appeal(task)
    body["task"] = _appeal_response(task, appeal_snapshot=snapshot).model_dump()
    if body.get("claimed"):
        await record_operation(
            app_id=app_id,
            entity_type="appeal",
            entity_id=task["id"],
            action="appeal_claim",
            operator_id=reviewer_id,
            summary="推流认领申诉",
            detail={"queue_key": queue_key, "appeal_type": task.get("appeal_type")},
        )
    return body


@router.get("/appeals")
async def list_appeals(
    app_id: str | None = Query(default=None),
    status: AppealStatus | None = Query(default=None),
    queue_key: str | None = Query(default=None),
    created_from: str | None = Query(default=None),
    created_to: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    store: AppealStore = Depends(_get_appeal_store),
):
    if queue_key and app_id:
        try:
            return await list_appeals_for_queue(
                app_id,
                queue_key,
                status=status.value if status else None,
                created_from=created_from,
                created_to=created_to,
                limit=limit,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
    items = await store.list_appeals(
        app_id=app_id,
        status=status.value if status else None,
        limit=limit,
    )
    from cgrc.services.review_queue_service import filter_reviews_by_time as filter_items_by_time

    items = filter_items_by_time(items, created_from=created_from, created_to=created_to)
    return {"items": [_appeal_response(i).model_dump() for i in items], "total": len(items)}


@router.get("/appeals/{appeal_id}", response_model=AppealResponse)
async def get_appeal(appeal_id: str, store: AppealStore = Depends(_get_appeal_store)):
    item = await store.get_by_id(appeal_id)
    if not item:
        raise HTTPException(status_code=404, detail="appeal not found")
    snapshot = await _build_snapshot_for_appeal(item)
    return _appeal_response(item, appeal_snapshot=snapshot)


@router.post("/appeals/{appeal_id}/claim", response_model=AppealResponse)
async def claim_appeal(
    appeal_id: str,
    body: AppealClaimRequest,
    store: AppealStore = Depends(_get_appeal_store),
):
    item = await store.claim(appeal_id, body.reviewer_id)
    if not item:
        raise HTTPException(status_code=409, detail="appeal not claimable")
    await record_operation(
        app_id=item["app_id"],
        entity_type="appeal",
        entity_id=appeal_id,
        action="appeal_claim",
        operator_id=body.reviewer_id,
        summary="认领申诉",
        detail={"appeal_type": item["appeal_type"], "target_id": item["target_id"]},
    )
    return _appeal_response(item)


@router.post("/appeals/{appeal_id}/decide", response_model=AppealDecideResponse)
async def decide_appeal_task(appeal_id: str, body: AppealDecideRequest):
    try:
        async with open_appeal_store() as appeal_store, open_penalty_store() as penalty_store, open_content_store() as content_store:
            result = await decide_appeal(
                appeal_store,
                penalty_store,
                content_store,
                appeal_id=appeal_id,
                reviewer_id=body.reviewer_id,
                approved=body.decision == "approve",
                note=body.note,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return AppealDecideResponse(**result)
