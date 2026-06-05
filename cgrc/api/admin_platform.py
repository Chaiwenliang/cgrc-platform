"""Platform admin APIs — app onboarding & reviewer management (CAP-15)."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field

from cgrc.core.enums import AppIntegrationStatus, ReviewerAccountStatus, ReviewerRole, Scene
from cgrc.services.admin_permissions import (
    PERMISSION_CATALOG,
    assert_app_writable,
    can_delete_apps,
    can_manage_apps,
    can_manage_reviewers,
    effective_permissions,
    filter_apps_for_operator,
    is_app_admin,
    is_platform_admin,
    permission_flags,
)
from cgrc.services.app_registry_store import AppRegistryStore, DatabaseAppRegistryStore, get_memory_app_registry, use_database_backend
from cgrc.services.integration_webhook_sync import sync_integration_webhook
from cgrc.services.reviewer_store import DatabaseReviewerStore, ReviewerStore, get_memory_reviewer_store

router = APIRouter()


class AppProductConfig(BaseModel):
    product_key: str = Field(min_length=1, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    display_name: str = Field(min_length=1, max_length=128)
    scenes: list[Scene] = Field(min_length=1)
    enabled: bool = True


class AppCreateRequest(BaseModel):
    app_key: str = Field(min_length=2, max_length=64, pattern=r"^[a-z][a-z0-9_]*$")
    display_name: str = Field(min_length=1, max_length=128)
    description: str | None = None
    products: list[AppProductConfig] = Field(min_length=1)
    integration: dict[str, Any] | None = None


class AppealMachineReviewConfig(BaseModel):
    enabled: bool = True
    auto_reject_confidence: float = Field(default=0.95, ge=0.0, le=1.0)
    min_reason_length: int = Field(default=5, ge=0)
    reject_keywords: list[str] = Field(default_factory=lambda: ["frivolous"])
    short_reason_route: str = Field(default="reject", pattern=r"^(reject|human)$")


class OperatorConsoleConfig(BaseModel):
    review_path: str = "/reviews"
    appeal_path: str = "/appeals"


class AppIntegrationConfig(BaseModel):
    api_base_url: str = "http://127.0.0.1:8000"
    webhook_url: str = ""
    webhook_secret: str = ""
    callback_events: list[str] = Field(default_factory=lambda: ["content.governance_completed"])
    checklist_completed: list[str] = Field(default_factory=list)
    appeal_machine_review: AppealMachineReviewConfig = Field(default_factory=AppealMachineReviewConfig)
    operator_console: OperatorConsoleConfig = Field(default_factory=OperatorConsoleConfig)


class AppUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = None
    status: AppIntegrationStatus | None = None
    products: list[AppProductConfig] | None = None
    integration: AppIntegrationConfig | None = None


class AppResponse(BaseModel):
    id: str
    app_key: str
    display_name: str
    description: str | None = None
    status: str
    products: list[dict[str, Any]]
    integration: dict[str, Any]
    owner_reviewer_id: str | None = None


class ReviewerCreateRequest(BaseModel):
    reviewer_id: str = Field(min_length=2, max_length=64)
    display_name: str = Field(min_length=1, max_length=128)
    role: ReviewerRole = ReviewerRole.REVIEWER
    app_ids: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    queue_keys: list[str] = Field(default_factory=list)


class ReviewerBatchItem(BaseModel):
    reviewer_id: str
    display_name: str
    role: ReviewerRole = ReviewerRole.REVIEWER
    app_ids: list[str] = Field(default_factory=list)
    permissions: list[str] = Field(default_factory=list)
    queue_keys: list[str] = Field(default_factory=list)
    status: ReviewerAccountStatus | None = None


class ReviewerBatchRequest(BaseModel):
    items: list[ReviewerBatchItem] = Field(min_length=1)
    replace_existing: bool = False


class ReviewerUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=128)
    role: ReviewerRole | None = None
    app_ids: list[str] | None = None
    permissions: list[str] | None = None
    queue_keys: list[str] | None = None
    status: ReviewerAccountStatus | None = None


class ReviewerResponse(BaseModel):
    id: str
    reviewer_id: str
    display_name: str
    role: str
    app_ids: list[str]
    permissions: list[str]
    queue_keys: list[str]
    status: str


async def _get_app_store() -> AsyncGenerator[AppRegistryStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseAppRegistryStore(session)
    else:
        yield get_memory_app_registry()


async def _get_reviewer_store() -> AsyncGenerator[ReviewerStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseReviewerStore(session)
    else:
        yield get_memory_reviewer_store()


def _products_payload(products: list[AppProductConfig]) -> list[dict[str, Any]]:
    return [
        {
            "product_key": p.product_key,
            "display_name": p.display_name,
            "scenes": [s.value for s in p.scenes],
            "enabled": p.enabled,
        }
        for p in products
    ]


def _app_response(record: dict[str, Any]) -> AppResponse:
    return AppResponse(
        id=record["id"],
        app_key=record["app_key"],
        display_name=record["display_name"],
        description=record.get("description"),
        status=record["status"],
        products=list(record.get("products") or []),
        integration=dict(record.get("integration") or {}),
        owner_reviewer_id=record.get("owner_reviewer_id"),
    )


def _reviewer_response(record: dict[str, Any]) -> ReviewerResponse:
    perms = list(record.get("permissions") or [])
    return ReviewerResponse(
        id=record["id"],
        reviewer_id=record["reviewer_id"],
        display_name=record["display_name"],
        role=record["role"],
        app_ids=list(record.get("app_ids") or []),
        permissions=perms,
        queue_keys=list(record.get("queue_keys") or []),
        status=record["status"],
    )


async def _resolve_operator(
    reviewer_store: ReviewerStore,
    operator_id: str | None,
) -> dict[str, Any] | None:
    if not operator_id:
        return None
    return await reviewer_store.get_by_reviewer_id(operator_id)


async def _is_bootstrap(reviewer_store: ReviewerStore) -> bool:
    return len(await reviewer_store.list_reviewers()) == 0


def _require_operator(operator: dict[str, Any] | None) -> dict[str, Any]:
    if not operator:
        raise HTTPException(status_code=401, detail="operator required (X-Operator-Id header)")
    if operator.get("status") != ReviewerAccountStatus.ACTIVE.value:
        raise HTTPException(status_code=403, detail="operator disabled")
    return operator


@router.post("/admin/apps", response_model=AppResponse)
async def create_app(
    body: AppCreateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    app_store: AppRegistryStore = Depends(_get_app_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not can_manage_apps(operator):
        raise HTTPException(status_code=403, detail="admin permission required for app onboarding")
    try:
        record = await app_store.create(
            app_key=body.app_key,
            display_name=body.display_name,
            description=body.description,
            products=_products_payload(body.products),
            integration=body.integration,
            owner_reviewer_id=operator["reviewer_id"],
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    if is_app_admin(operator) and not is_platform_admin(operator):
        app_ids = list(operator.get("app_ids") or [])
        if body.app_key not in app_ids:
            app_ids.append(body.app_key)
            await reviewer_store.update(operator["id"], app_ids=app_ids)

    await sync_integration_webhook(record["app_key"], record.get("integration") or {})
    return _app_response(record)


@router.get("/admin/apps")
async def list_apps(
    status: AppIntegrationStatus | None = Query(default=None),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    app_store: AppRegistryStore = Depends(_get_app_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = await _resolve_operator(reviewer_store, x_operator_id)
    items = await app_store.list_apps(status=status.value if status else None)
    if operator:
        items = filter_apps_for_operator(items, operator)
    return {"items": [_app_response(i) for i in items]}


@router.get("/admin/apps/{record_id}", response_model=AppResponse)
async def get_app(
    record_id: str,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    app_store: AppRegistryStore = Depends(_get_app_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = await _resolve_operator(reviewer_store, x_operator_id)
    record = await app_store.get_by_id(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="app not found")
    if operator and record not in filter_apps_for_operator([record], operator):
        raise HTTPException(status_code=403, detail="no permission for this app")
    return _app_response(record)


@router.put("/admin/apps/{record_id}", response_model=AppResponse)
async def update_app(
    record_id: str,
    body: AppUpdateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    app_store: AppRegistryStore = Depends(_get_app_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    record = await app_store.get_by_id(record_id)
    if not record:
        raise HTTPException(status_code=404, detail="app not found")
    try:
        assert_app_writable(operator, record["app_key"], creating=False)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    updated = await app_store.update(
        record_id,
        display_name=body.display_name,
        description=body.description,
        status=body.status.value if body.status else None,
        products=_products_payload(body.products) if body.products is not None else None,
        integration=body.integration.model_dump() if body.integration is not None else None,
    )
    assert updated is not None
    await sync_integration_webhook(updated["app_key"], updated.get("integration") or {})
    return _app_response(updated)


@router.delete("/admin/apps/{record_id}")
async def delete_app(
    record_id: str,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    app_store: AppRegistryStore = Depends(_get_app_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not can_delete_apps(operator):
        raise HTTPException(status_code=403, detail="delete_apps permission required")
    ok = await app_store.delete(record_id)
    if not ok:
        raise HTTPException(status_code=404, detail="app not found")
    return {"id": record_id, "status": "deleted"}


@router.post("/admin/reviewers", response_model=ReviewerResponse)
async def create_reviewer(
    body: ReviewerCreateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = await _resolve_operator(reviewer_store, x_operator_id)
    if not await _is_bootstrap(reviewer_store):
        operator = _require_operator(operator)
        if not can_manage_reviewers(operator):
            raise HTTPException(status_code=403, detail="platform admin required")
    try:
        record = await reviewer_store.create(
            reviewer_id=body.reviewer_id,
            display_name=body.display_name,
            role=body.role.value,
            app_ids=body.app_ids,
            permissions=body.permissions,
            queue_keys=body.queue_keys,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return _reviewer_response(record)


@router.post("/admin/reviewers/batch")
async def batch_import_reviewers(
    body: ReviewerBatchRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = await _resolve_operator(reviewer_store, x_operator_id)
    if not await _is_bootstrap(reviewer_store):
        operator = _require_operator(operator)
        if not can_manage_reviewers(operator):
            raise HTTPException(status_code=403, detail="platform admin required")
    payload = [
        {
            "reviewer_id": i.reviewer_id,
            "display_name": i.display_name,
            "role": i.role.value,
            "app_ids": i.app_ids,
            "permissions": i.permissions,
            "queue_keys": i.queue_keys,
            **({"status": i.status.value} if i.status else {}),
        }
        for i in body.items
    ]
    return await reviewer_store.batch_upsert(payload, replace=body.replace_existing)


@router.get("/admin/reviewers")
async def list_reviewers(
    app_id: str | None = Query(default=None),
    status: ReviewerAccountStatus | None = Query(default=None),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = await _resolve_operator(reviewer_store, x_operator_id)
    if operator and not can_manage_reviewers(operator) and app_id:
        items = await reviewer_store.list_reviewers(app_id=app_id, status=status.value if status else None)
    elif operator and not can_manage_reviewers(operator):
        items = await reviewer_store.list_reviewers(app_id=app_id, status=status.value if status else None)
    else:
        items = await reviewer_store.list_reviewers(app_id=app_id, status=status.value if status else None)
    return {"items": [_reviewer_response(i) for i in items]}


@router.put("/admin/reviewers/{record_id}", response_model=ReviewerResponse)
async def update_reviewer(
    record_id: str,
    body: ReviewerUpdateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not can_manage_reviewers(operator):
        raise HTTPException(status_code=403, detail="platform admin required")
    record = await reviewer_store.update(
        record_id,
        display_name=body.display_name,
        role=body.role.value if body.role else None,
        app_ids=body.app_ids,
        permissions=body.permissions,
        queue_keys=body.queue_keys,
        status=body.status.value if body.status else None,
    )
    if not record:
        raise HTTPException(status_code=404, detail="reviewer not found")
    return _reviewer_response(record)


@router.delete("/admin/reviewers/{record_id}")
async def delete_reviewer(
    record_id: str,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    if not can_manage_reviewers(operator):
        raise HTTPException(status_code=403, detail="platform admin required")
    ok = await reviewer_store.delete(record_id)
    if not ok:
        raise HTTPException(status_code=404, detail="reviewer not found")
    return {"id": record_id, "status": "deleted"}


@router.get("/admin/permissions/catalog")
async def get_permissions_catalog():
    return {"items": PERMISSION_CATALOG}


@router.get("/admin/me")
async def get_operator_profile(
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    perms = sorted(effective_permissions(operator))
    return {
        "reviewer_id": operator["reviewer_id"],
        "display_name": operator["display_name"],
        "role": operator["role"],
        "app_ids": operator.get("app_ids") or [],
        "queue_keys": list(operator.get("queue_keys") or []),
        "permissions": perms,
        "permission_flags": permission_flags(operator),
    }
