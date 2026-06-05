"""Model endpoint configuration API — CAP-30."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel

from cgrc.services.admin_permissions import assert_app_readable, assert_app_writable
from cgrc.services.app_registry_store import AppRegistryStore, DatabaseAppRegistryStore, get_memory_app_registry, use_database_backend
from cgrc.services.integration_spec import normalize_integration_config
from cgrc.services.model_endpoint_config import (
    SLOT_CATALOG,
    model_endpoints_from_integration,
    normalize_app_slot,
    platform_defaults,
    resolve_all_for_app,
)
from cgrc.services.reviewer_store import DatabaseReviewerStore, ReviewerStore, get_memory_reviewer_store
from cgrc.core.enums import ReviewerAccountStatus

router = APIRouter()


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


class AppModelSlotConfig(BaseModel):
    enabled: bool = False
    use_platform_default: bool = True
    base_url: str = ""
    model: str = ""
    timeout_seconds: int | None = None


class AppModelEndpointsUpdate(BaseModel):
    content_pre_review: AppModelSlotConfig | None = None
    content_qc: AppModelSlotConfig | None = None
    appeal_pre_review: AppModelSlotConfig | None = None
    appeal_qc: AppModelSlotConfig | None = None
    assistant: AppModelSlotConfig | None = None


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


@router.get("/admin/model-config/catalog")
async def get_model_catalog():
    return {"slots": SLOT_CATALOG}


@router.get("/admin/model-config/platform-defaults")
async def get_platform_model_defaults(
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    return {"defaults": platform_defaults(), "note": "平台默认来自 config.yaml / CGRC_MODELS__* 环境变量"}


@router.get("/admin/model-config")
async def get_app_model_config(
    app_id: str = Query(..., description="App key"),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    app_store: AppRegistryStore = Depends(_get_app_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    try:
        assert_app_readable(operator, app_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    app = await app_store.get_by_key(app_id)
    if not app:
        raise HTTPException(status_code=404, detail="app not found")
    integration = normalize_integration_config(app.get("integration"))
    return {
        "app_id": app_id,
        "platform_defaults": platform_defaults(),
        "app_overrides": model_endpoints_from_integration(integration),
        "resolved": resolve_all_for_app(integration),
    }


@router.put("/admin/model-config")
async def update_app_model_config(
    body: AppModelEndpointsUpdate,
    app_id: str = Query(...),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    app_store: AppRegistryStore = Depends(_get_app_store),
    reviewer_store: ReviewerStore = Depends(_get_reviewer_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    record = await app_store.get_by_key(app_id)
    if not record:
        raise HTTPException(status_code=404, detail="app not found")
    try:
        assert_app_writable(operator, app_id, creating=False)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    integration = normalize_integration_config(record.get("integration"))
    current = model_endpoints_from_integration(integration)
    payload = body.model_dump(exclude_unset=True)
    for key, slot_body in payload.items():
        if slot_body is None:
            continue
        merged = {**current.get(key, {}), **slot_body}
        current[key] = normalize_app_slot(merged)
    integration["model_endpoints"] = current

    updated = await app_store.update(record["id"], integration=integration)
    assert updated is not None
    integration_norm = normalize_integration_config(updated.get("integration"))
    return {
        "app_id": app_id,
        "platform_defaults": platform_defaults(),
        "app_overrides": model_endpoints_from_integration(integration_norm),
        "resolved": resolve_all_for_app(integration_norm),
    }
