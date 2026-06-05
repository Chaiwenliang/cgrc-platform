"""Admin operations: audit logs, queue config, integration spec — CAP-16."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field

from cgrc.core.enums import AdminPermission, ExposureTier, GovernanceDecision, PublicVisibility, QueueKind, ReviewerAccountStatus
from cgrc.services.admin_permissions import assert_app_readable, can_manage_content, can_work_appeals, can_work_reviews, has_permission
from cgrc.services.content_governance_patch import patch_content_governance
from cgrc.services.audit_log_service import search_audit_logs
from cgrc.services.audit_log_store import (
    AuditLogStore,
    DatabaseAuditLogStore,
    get_memory_audit_log_store,
    use_database_backend as audit_use_db,
)
from cgrc.services.integration_spec import DEFAULT_INTEGRATION_CONFIG, INTEGRATION_SPEC
from cgrc.services.queue_config_store import (
    DatabaseQueueConfigStore,
    QueueConfigStore,
    get_memory_queue_config_store,
    use_database_backend as queue_use_db,
)
from cgrc.services.queue_presets import DEMO_APPEAL_QUEUES, DEMO_REVIEW_QUEUES
from cgrc.services.reviewer_store import DatabaseReviewerStore, ReviewerStore, get_memory_reviewer_store, use_database_backend
from cgrc.services.strategy_presets import DEMO_STRATEGIES
from cgrc.services.strategy_store import (
    DatabaseStrategyStore,
    StrategyStore,
    get_memory_strategy_store,
    use_database_backend as strategy_use_db,
)
from cgrc.services.wordlist_presets import DEMO_WORDLISTS
from cgrc.services.wordlist_service import open_wordlist_store, sync_wordlist_to_registry
from cgrc.services.wordlist_store import DatabaseWordlistStore, WordlistStore, get_memory_wordlist_store, use_database_backend as wordlist_use_db

router = APIRouter()


class QueueCreateRequest(BaseModel):
    app_id: str
    queue_key: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    display_name: str = Field(min_length=1, max_length=128)
    queue_kind: QueueKind
    description: str | None = None
    match_scenes: list[str] = Field(default_factory=list)
    match_policy_bundles: list[str] = Field(default_factory=list)
    match_statuses: list[str] = Field(default_factory=list)
    priority: int = 100
    enabled: bool = True


class ContentGovernancePatchRequest(BaseModel):
    app_id: str
    governance_decision: GovernanceDecision | None = None
    public_visibility: PublicVisibility | None = None
    exposure_tier: ExposureTier | None = None
    note: str | None = Field(default=None, max_length=2000)


class QueueUpdateRequest(BaseModel):
    display_name: str | None = None
    description: str | None = None
    match_scenes: list[str] | None = None
    match_policy_bundles: list[str] | None = None
    match_statuses: list[str] | None = None
    priority: int | None = None
    enabled: bool | None = None


class QueueResponse(BaseModel):
    id: str
    app_id: str
    queue_key: str
    display_name: str
    queue_kind: str
    description: str | None = None
    match_scenes: list[str]
    match_policy_bundles: list[str]
    match_statuses: list[str]
    priority: int
    enabled: bool


async def _get_queue_store() -> AsyncGenerator[QueueConfigStore, None]:
    if queue_use_db():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseQueueConfigStore(session)
    else:
        yield get_memory_queue_config_store()


async def _get_audit_store() -> AsyncGenerator[AuditLogStore, None]:
    if audit_use_db():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseAuditLogStore(session)
    else:
        yield get_memory_audit_log_store()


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
    if operator.get("status") != ReviewerAccountStatus.ACTIVE.value:
        raise HTTPException(status_code=403, detail="operator disabled")
    return operator


def _queue_response(record: dict[str, Any]) -> QueueResponse:
    return QueueResponse(
        id=record["id"],
        app_id=record["app_id"],
        queue_key=record["queue_key"],
        display_name=record["display_name"],
        queue_kind=record["queue_kind"],
        description=record.get("description"),
        match_scenes=list(record.get("match_scenes") or []),
        match_policy_bundles=list(record.get("match_policy_bundles") or []),
        match_statuses=list(record.get("match_statuses") or []),
        priority=record.get("priority", 100),
        enabled=bool(record.get("enabled", True)),
    )


@router.get("/admin/integration-spec")
async def get_integration_spec():
    return {"spec": INTEGRATION_SPEC, "default_config": DEFAULT_INTEGRATION_CONFIG}


@router.get("/admin/audit-logs")
async def list_audit_logs(
    app_id: str | None = Query(default=None),
    entity_type: str | None = Query(default=None),
    entity_id: str | None = Query(default=None),
    action: str | None = Query(default=None),
    operator_id: str | None = Query(default=None),
    q: str | None = Query(default=None, description="关键词：摘要/操作/实体/操作人/detail"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not has_permission(operator, AdminPermission.VIEW_AUDIT_LOGS.value) and not has_permission(
        operator, AdminPermission.VIEW_DASHBOARD.value
    ):
        raise HTTPException(status_code=403, detail="view_audit_logs permission required")
    return await search_audit_logs(
        app_id=app_id,
        entity_type=entity_type,
        entity_id=entity_id,
        action=action,
        operator_id=operator_id,
        q=q,
        limit=limit,
        offset=offset,
    )


@router.get("/admin/queues", response_model=dict)
async def list_queues(
    app_id: str = Query(...),
    queue_kind: QueueKind | None = Query(default=None),
    enabled_only: bool = Query(default=False),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    queue_store: QueueConfigStore = Depends(_get_queue_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not (
        can_work_reviews(operator)
        or can_work_appeals(operator)
        or has_permission(operator, AdminPermission.MANAGE_QUEUES.value)
    ):
        raise HTTPException(status_code=403, detail="queue access denied")
    items = await queue_store.list_queues(
        app_id=app_id,
        queue_kind=queue_kind.value if queue_kind else None,
        enabled_only=enabled_only,
    )
    return {"items": [_queue_response(i) for i in items]}


@router.post("/admin/queues", response_model=QueueResponse)
async def create_queue(
    body: QueueCreateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    queue_store: QueueConfigStore = Depends(_get_queue_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not has_permission(operator, AdminPermission.MANAGE_QUEUES.value):
        raise HTTPException(status_code=403, detail="manage_queues permission required")
    existing = await queue_store.get_by_key(body.app_id, body.queue_key)
    if existing:
        raise HTTPException(status_code=409, detail="queue_key already exists")
    record = await queue_store.create(
        app_id=body.app_id,
        queue_key=body.queue_key,
        display_name=body.display_name,
        queue_kind=body.queue_kind.value,
        description=body.description,
        match_scenes=body.match_scenes,
        match_policy_bundles=body.match_policy_bundles,
        match_statuses=body.match_statuses,
        priority=body.priority,
        enabled=body.enabled,
    )
    return _queue_response(record)


@router.put("/admin/queues/{queue_id}", response_model=QueueResponse)
async def update_queue(
    queue_id: str,
    body: QueueUpdateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    queue_store: QueueConfigStore = Depends(_get_queue_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not has_permission(operator, AdminPermission.MANAGE_QUEUES.value):
        raise HTTPException(status_code=403, detail="manage_queues permission required")
    record = await queue_store.update(
        queue_id,
        display_name=body.display_name,
        description=body.description,
        match_scenes=body.match_scenes,
        match_policy_bundles=body.match_policy_bundles,
        match_statuses=body.match_statuses,
        priority=body.priority,
        enabled=body.enabled,
    )
    if not record:
        raise HTTPException(status_code=404, detail="queue not found")
    return _queue_response(record)


@router.delete("/admin/queues/{queue_id}")
async def delete_queue(
    queue_id: str,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    queue_store: QueueConfigStore = Depends(_get_queue_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not has_permission(operator, AdminPermission.MANAGE_QUEUES.value):
        raise HTTPException(status_code=403, detail="manage_queues permission required")
    ok = await queue_store.delete(queue_id)
    if not ok:
        raise HTTPException(status_code=404, detail="queue not found")
    return {"status": "deleted", "id": queue_id}


@router.post("/admin/queues/seed-demo")
async def seed_demo_queues(
    app_id: str = Query(default="app_demo"),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    queue_store: QueueConfigStore = Depends(_get_queue_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not has_permission(operator, AdminPermission.MANAGE_QUEUES.value):
        raise HTTPException(status_code=403, detail="manage_queues permission required")
    created = 0
    for raw in [*DEMO_REVIEW_QUEUES, *DEMO_APPEAL_QUEUES]:
        if await queue_store.get_by_key(app_id, str(raw["queue_key"])):
            continue
        await queue_store.create(app_id=app_id, **raw)
        created += 1
    return {"app_id": app_id, "created": created}


@router.post("/admin/queues/seed-demo-review")
async def seed_demo_review_queues(
    app_id: str = Query(default="app_demo"),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    queue_store: QueueConfigStore = Depends(_get_queue_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    """仅创建人审测试队列；审核员（manage_reviews）也可调用。"""
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not has_permission(operator, AdminPermission.MANAGE_QUEUES.value) and not can_work_reviews(operator):
        raise HTTPException(status_code=403, detail="manage_reviews or manage_queues permission required")
    created = 0
    for raw in DEMO_REVIEW_QUEUES:
        if await queue_store.get_by_key(app_id, str(raw["queue_key"])):
            continue
        await queue_store.create(app_id=app_id, **raw)
        created += 1
    return {"app_id": app_id, "created": created, "queue_keys": [str(q["queue_key"]) for q in DEMO_REVIEW_QUEUES]}


@router.post("/admin/demo/seed-comment-review-case")
async def seed_demo_comment_review_case(
    app_id: str = Query(default="app_demo"),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    """注入带作者画像/标签/处罚的 demo 评论人审 Case，便于推流页验收。"""
    from cgrc.services.content_store import DatabaseContentStore, get_memory_store, use_database_backend
    from cgrc.services.demo_review_case_seed import seed_demo_comment_review_case
    from cgrc.services.penalty_store import DatabasePenaltyStore, get_memory_penalty_store
    from cgrc.services.tag_store import DatabaseTagStore, get_memory_tag_store

    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not has_permission(operator, AdminPermission.MANAGE_QUEUES.value) and not can_work_reviews(operator):
        raise HTTPException(status_code=403, detail="manage_reviews or manage_queues permission required")

    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            body = await seed_demo_comment_review_case(
                app_id=app_id,
                content_store=DatabaseContentStore(session),
                tag_store=DatabaseTagStore(session),
                penalty_store=DatabasePenaltyStore(session),
            )
    else:
        body = await seed_demo_comment_review_case(
            app_id=app_id,
            content_store=get_memory_store(),
            tag_store=get_memory_tag_store(),
            penalty_store=get_memory_penalty_store(),
        )
    return body


class WordlistCreateRequest(BaseModel):
    app_id: str
    list_key: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    display_name: str = Field(min_length=1, max_length=128)
    description: str | None = None
    words: list[str] = Field(default_factory=list)
    enabled: bool = True


class WordlistUpdateRequest(BaseModel):
    display_name: str | None = None
    description: str | None = None
    words: list[str] | None = None
    enabled: bool | None = None


class WordlistResponse(BaseModel):
    id: str
    app_id: str
    list_key: str
    display_name: str
    description: str | None = None
    words: list[str]
    enabled: bool
    created_at: str | None = None
    updated_at: str | None = None


async def _get_wordlist_store() -> AsyncGenerator[WordlistStore, None]:
    if wordlist_use_db():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseWordlistStore(session)
    else:
        yield get_memory_wordlist_store()


def _wordlist_response(record: dict[str, Any]) -> WordlistResponse:
    created = record.get("created_at")
    updated = record.get("updated_at")
    return WordlistResponse(
        id=record["id"],
        app_id=record["app_id"],
        list_key=record["list_key"],
        display_name=record["display_name"],
        description=record.get("description"),
        words=list(record.get("words") or []),
        enabled=bool(record.get("enabled", True)),
        created_at=created.isoformat() if hasattr(created, "isoformat") else created,
        updated_at=updated.isoformat() if hasattr(updated, "isoformat") else updated,
    )


@router.get("/admin/wordlists")
async def list_wordlists(
    app_id: str = Query(...),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    wordlist_store: WordlistStore = Depends(_get_wordlist_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not has_permission(operator, AdminPermission.MANAGE_STRATEGIES.value):
        raise HTTPException(status_code=403, detail="manage_strategies permission required")
    items = await wordlist_store.list_by_app(app_id)
    return {"items": [_wordlist_response(i) for i in items]}


@router.post("/admin/wordlists", response_model=WordlistResponse)
async def create_wordlist(
    body: WordlistCreateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    wordlist_store: WordlistStore = Depends(_get_wordlist_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not has_permission(operator, AdminPermission.MANAGE_STRATEGIES.value):
        raise HTTPException(status_code=403, detail="manage_strategies permission required")
    try:
        record = await wordlist_store.create(
            app_id=body.app_id,
            list_key=body.list_key,
            display_name=body.display_name,
            description=body.description,
            words=body.words,
            enabled=body.enabled,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    await sync_wordlist_to_registry(record)
    return _wordlist_response(record)


@router.post("/admin/wordlists/seed-demo")
async def seed_demo_wordlists(
    app_id: str = Query(default="app_demo"),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    wordlist_store: WordlistStore = Depends(_get_wordlist_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not has_permission(operator, AdminPermission.MANAGE_STRATEGIES.value):
        raise HTTPException(status_code=403, detail="manage_strategies permission required")
    created = 0
    for raw in DEMO_WORDLISTS:
        if await wordlist_store.get_by_key(app_id, str(raw["list_key"])):
            continue
        record = await wordlist_store.create(app_id=app_id, **raw)
        await sync_wordlist_to_registry(record)
        created += 1
    return {"app_id": app_id, "created": created, "list_keys": [str(w["list_key"]) for w in DEMO_WORDLISTS]}


@router.post("/admin/strategies/seed-demo")
async def seed_demo_strategies(
    app_id: str = Query(default="app_demo"),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not has_permission(operator, AdminPermission.MANAGE_STRATEGIES.value):
        raise HTTPException(status_code=403, detail="manage_strategies permission required")

    async def _seed(store: StrategyStore) -> dict[str, Any]:
        created = 0
        names: list[str] = []
        for raw in DEMO_STRATEGIES:
            existing = await store.find_by_name(
                app_id=app_id,
                domain=str(raw["domain"]),
                bundle=str(raw["bundle"]),
                name=str(raw["name"]),
            )
            if existing:
                continue
            await store.create(
                app_id=app_id,
                domain=str(raw["domain"]),
                bundle=str(raw["bundle"]),
                name=str(raw["name"]),
                config=raw["config"],
                description=raw.get("description"),
                owner_name=raw.get("owner_name"),
                business_owner=raw.get("business_owner"),
                goal_summary=raw.get("goal_summary"),
                expected_effect=raw.get("expected_effect"),
                created_by=x_operator_id,
            )
            created += 1
            names.append(str(raw["name"]))
        return {"app_id": app_id, "created": created, "names": names}

    if strategy_use_db():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            return await _seed(DatabaseStrategyStore(session))
    return await _seed(get_memory_strategy_store())


@router.put("/admin/wordlists/{wordlist_id}", response_model=WordlistResponse)
async def update_wordlist(
    wordlist_id: str,
    body: WordlistUpdateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    wordlist_store: WordlistStore = Depends(_get_wordlist_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not has_permission(operator, AdminPermission.MANAGE_STRATEGIES.value):
        raise HTTPException(status_code=403, detail="manage_strategies permission required")
    record = await wordlist_store.update(
        wordlist_id,
        display_name=body.display_name,
        description=body.description,
        words=body.words,
        enabled=body.enabled,
    )
    if not record:
        raise HTTPException(status_code=404, detail="wordlist not found")
    await sync_wordlist_to_registry(record)
    return _wordlist_response(record)


@router.patch("/admin/content/{content_id}/governance")
async def patch_content_governance_endpoint(
    content_id: str,
    body: ContentGovernancePatchRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not can_manage_content(operator):
        raise HTTPException(status_code=403, detail="manage_content permission required")
    try:
        assert_app_readable(operator, body.app_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    try:
        return await patch_content_governance(
            app_id=body.app_id,
            content_id=content_id,
            operator=operator,
            governance_decision=body.governance_decision.value if body.governance_decision else None,
            public_visibility=body.public_visibility.value if body.public_visibility else None,
            exposure_tier=body.exposure_tier.value if body.exposure_tier else None,
            note=body.note,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/admin/wordlists/{wordlist_id}")
async def delete_wordlist(
    wordlist_id: str,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    wordlist_store: WordlistStore = Depends(_get_wordlist_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not has_permission(operator, AdminPermission.MANAGE_STRATEGIES.value):
        raise HTTPException(status_code=403, detail="manage_strategies permission required")
    existing = await wordlist_store.get_by_id(wordlist_id)
    if not existing:
        raise HTTPException(status_code=404, detail="wordlist not found")
    ok = await wordlist_store.delete(wordlist_id)
    if not ok:
        raise HTTPException(status_code=404, detail="wordlist not found")
    from cgrc.services.wordlist_registry import remove_wordlist

    remove_wordlist(existing["app_id"], existing["list_key"])
    return {"status": "deleted", "id": wordlist_id}
