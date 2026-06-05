"""Human review queue APIs — CAP-09."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from cgrc.core.enums import ReviewStatus
from cgrc.services.audit_service import record_operation
from cgrc.services.review_content_snapshot import build_review_content_snapshot
from cgrc.services.review_queue_service import (
    list_review_queue_overview,
    list_reviews_for_queue,
    next_review_for_queue,
)
from cgrc.services.review_service import decide_review, open_content_store, open_review_store
from cgrc.services.review_store import DatabaseReviewStore, ReviewStore, get_memory_review_store, use_database_backend

router = APIRouter()


class ReviewClaimRequest(BaseModel):
    reviewer_id: str


class ReviewDecideRequest(BaseModel):
    reviewer_id: str
    decision: Literal["approve", "reject"]
    note: str | None = None


class ReviewTaskResponse(BaseModel):
    id: str
    content_id: str
    app_id: str
    scene: str
    status: str
    hit_rule_id: str | None = None
    policy_bundle: str | None = None
    queue_key: str | None = None
    model_hints: dict | None = None
    assignee_id: str | None = None
    reviewer_note: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    content_snapshot: dict[str, Any] | None = None


def _review_response(item: dict, *, content_snapshot: dict[str, Any] | None = None) -> ReviewTaskResponse:
    row = dict(item)
    for key in ("created_at", "updated_at"):
        val = row.get(key)
        if val is not None and hasattr(val, "isoformat"):
            row[key] = val.isoformat()
    return ReviewTaskResponse(
        id=row["id"],
        content_id=row["content_id"],
        app_id=row["app_id"],
        scene=row["scene"],
        status=row["status"],
        hit_rule_id=row.get("hit_rule_id"),
        policy_bundle=row.get("policy_bundle"),
        queue_key=row.get("queue_key"),
        model_hints=row.get("model_hints"),
        assignee_id=row.get("assignee_id"),
        reviewer_note=row.get("reviewer_note"),
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
        content_snapshot=content_snapshot,
    )


class ReviewDecideResponse(BaseModel):
    review_id: str
    content_id: str
    status: str
    governance_decision: str
    public_visibility: str
    exposure_tier: str
    exposure_weight: float


async def _get_review_store() -> AsyncGenerator[ReviewStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseReviewStore(session)
    else:
        yield get_memory_review_store()


@router.get("/reviews/queues/overview")
async def get_review_queues_overview(
    app_id: str = Query(...),
    created_from: str | None = Query(default=None, description="创建时间起 YYYY-MM-DD 或 ISO"),
    created_to: str | None = Query(default=None, description="创建时间止 YYYY-MM-DD 或 ISO"),
):
    return await list_review_queue_overview(app_id, created_from=created_from, created_to=created_to)


@router.get("/reviews/queues/{queue_key}/next")
async def get_queue_next_review(
    queue_key: str,
    app_id: str = Query(...),
    reviewer_id: str = Query(..., description="当前审核员，用于认领与恢复进行中任务"),
    exclude_review_id: str | None = Query(default=None),
    auto_claim: bool = Query(default=True),
    store: ReviewStore = Depends(_get_review_store),
):
    """推流取下一条待审任务：优先恢复本人进行中，否则 FIFO 认领 pending。"""
    try:
        body = await next_review_for_queue(
            app_id,
            queue_key,
            reviewer_id,
            store,
            exclude_review_id=exclude_review_id,
            auto_claim=auto_claim,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    task = body.get("task")
    if not task:
        return body

    snapshot: dict[str, Any] | None = None
    try:
        async with open_content_store() as content_store:
            content_item = await content_store.get_by_id(task["content_id"])
            if content_item:
                snapshot = await build_review_content_snapshot(content_item, content_store=content_store)
    except KeyError:
        snapshot = None

    body["task"] = _review_response(task, content_snapshot=snapshot).model_dump()
    if body.get("claimed"):
        await record_operation(
            app_id=app_id,
            entity_type="review",
            entity_id=task["id"],
            action="review_claim",
            operator_id=reviewer_id,
            summary="推流认领人审任务",
            detail={"content_id": task["content_id"], "queue_key": queue_key},
        )
    return body


@router.get("/reviews")
async def list_reviews(
    app_id: str | None = Query(default=None),
    status: ReviewStatus | None = Query(default=None),
    queue_key: str | None = Query(default=None),
    created_from: str | None = Query(default=None),
    created_to: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    store: ReviewStore = Depends(_get_review_store),
):
    if queue_key and app_id:
        try:
            body = await list_reviews_for_queue(
                app_id,
                queue_key,
                status=status.value if status else None,
                created_from=created_from,
                created_to=created_to,
                limit=limit,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return body
    items = await store.list_reviews(
        app_id=app_id,
        status=status.value if status else None,
        limit=limit,
    )
    from cgrc.services.review_queue_service import filter_reviews_by_time

    items = filter_reviews_by_time(items, created_from=created_from, created_to=created_to)
    return {"items": [_review_response(i).model_dump() for i in items], "total": len(items)}


@router.get("/reviews/{review_id}", response_model=ReviewTaskResponse)
async def get_review(review_id: str, store: ReviewStore = Depends(_get_review_store)):
    item = await store.get_by_id(review_id)
    if not item:
        raise HTTPException(status_code=404, detail="review not found")
    snapshot: dict[str, Any] | None = None
    try:
        async with open_content_store() as content_store:
            content_item = await content_store.get_by_id(item["content_id"])
            if content_item:
                snapshot = await build_review_content_snapshot(content_item, content_store=content_store)
    except KeyError:
        snapshot = None
    return _review_response(item, content_snapshot=snapshot)


@router.post("/reviews/{review_id}/claim", response_model=ReviewTaskResponse)
async def claim_review(
    review_id: str,
    body: ReviewClaimRequest,
    store: ReviewStore = Depends(_get_review_store),
):
    item = await store.claim(review_id, body.reviewer_id)
    if not item:
        raise HTTPException(status_code=409, detail="review not claimable")
    await record_operation(
        app_id=item["app_id"],
        entity_type="review",
        entity_id=review_id,
        action="review_claim",
        operator_id=body.reviewer_id,
        summary="认领人审任务",
        detail={"content_id": item["content_id"], "scene": item["scene"]},
    )
    return _review_response(item)


@router.post("/reviews/{review_id}/decide", response_model=ReviewDecideResponse)
async def decide_review_task(review_id: str, body: ReviewDecideRequest):
    try:
        async with open_review_store() as review_store, open_content_store() as content_store:
            result = await decide_review(
                review_store,
                content_store,
                review_id=review_id,
                reviewer_id=body.reviewer_id,
                approved=body.decision == "approve",
                note=body.note,
            )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return ReviewDecideResponse(**result)
