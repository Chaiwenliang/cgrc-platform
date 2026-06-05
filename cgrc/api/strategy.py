"""Strategy management CRUD APIs — CAP-12."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field

from cgrc.core.enums import StrategyDomain, StrategyStatus
from cgrc.services.audit_log_service import search_audit_logs
from cgrc.services.audit_service import record_operation
from cgrc.services.policy_engine import CONTENT_RULE_ACTIONS
from cgrc.services.strategy_config_builder import build_content_strategy_config, wrap_strategy_config_v2
from cgrc.services.strategy_impact_service import get_strategy_impact
from cgrc.services.strategy_service import activate_strategy, deactivate_strategy
from cgrc.services.strategy_templates import DISPOSAL_ACTIONS, STRATEGY_BUILDER_OPTIONS, STRATEGY_TEMPLATES
from cgrc.services.strategy_schema import normalize_strategy_config, schema_catalog, validate_strategy_config
from cgrc.services.strategy_store import DatabaseStrategyStore, StrategyStore, get_memory_strategy_store, use_database_backend

router = APIRouter()


class StrategyCreateRequest(BaseModel):
    app_id: str
    domain: StrategyDomain
    bundle: str = "default"
    name: str = Field(min_length=1, max_length=128)
    description: str | None = None
    owner_id: str | None = None
    owner_name: str | None = None
    business_owner: str | None = None
    goal_summary: str | None = None
    expected_effect: str | None = None
    config: dict[str, Any]


class StrategyUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    description: str | None = None
    owner_id: str | None = None
    owner_name: str | None = None
    business_owner: str | None = None
    goal_summary: str | None = None
    expected_effect: str | None = None
    config: dict[str, Any] | None = None
    bump_version: bool = False
    change_summary: str | None = None


class StrategyResponse(BaseModel):
    id: str
    app_id: str
    domain: str
    bundle: str
    name: str
    description: str | None = None
    owner_id: str | None = None
    owner_name: str | None = None
    business_owner: str | None = None
    goal_summary: str | None = None
    expected_effect: str | None = None
    version: int
    status: str
    config: dict[str, Any]


class StrategyVersionResponse(BaseModel):
    id: str
    strategy_id: str
    version_no: int
    change_summary: str | None = None
    config: dict[str, Any]
    created_by: str | None = None
    created_at: str | None = None


class StrategyScopeInput(BaseModel):
    product_keys: list[str] = Field(default_factory=list)
    scenes: list[str] = Field(default_factory=list)


class StrategyDispositionInput(BaseModel):
    review_queue_key: str | None = None
    appeal_queue_key: str | None = None
    qc_mode: str = "inherit"


class StrategyModelPipelineInput(BaseModel):
    content_pre_review: dict[str, Any] | None = None
    content_qc: dict[str, Any] | None = None
    appeal_pre_review: dict[str, Any] | None = None
    appeal_qc: dict[str, Any] | None = None


class StrategyBuildConfigRequest(BaseModel):
    action: str
    priority: int | None = Field(default=None, ge=1, le=1000)
    priority_tier: str | None = None
    rule_id: str | None = None
    field: str = "content.text"
    keywords: list[str] = Field(default_factory=list)
    wordlist_key: str | None = None
    likes_threshold: int | None = Field(default=None, ge=0)
    reports_threshold: int | None = Field(default=None, ge=0)
    notify_private_message: bool = False
    notify_template_key: str | None = None
    notify_message: str | None = None
    scope: StrategyScopeInput | None = None
    rule_scope: StrategyScopeInput | None = None
    disposition: StrategyDispositionInput | None = None
    model_pipeline: StrategyModelPipelineInput | None = None


async def _get_store() -> AsyncGenerator[StrategyStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseStrategyStore(session)
    else:
        yield get_memory_strategy_store()


def _to_response(record: dict[str, Any]) -> StrategyResponse:
    return StrategyResponse(
        id=record["id"],
        app_id=record["app_id"],
        domain=record["domain"],
        bundle=record["bundle"],
        name=record["name"],
        description=record.get("description"),
        owner_id=record.get("owner_id"),
        owner_name=record.get("owner_name"),
        business_owner=record.get("business_owner"),
        goal_summary=record.get("goal_summary"),
        expected_effect=record.get("expected_effect"),
        version=record["version"],
        status=record["status"],
        config=record["config_json"],
    )


def _version_response(record: dict[str, Any]) -> StrategyVersionResponse:
    created_at = record.get("created_at")
    return StrategyVersionResponse(
        id=record["id"],
        strategy_id=record["strategy_id"],
        version_no=record["version_no"],
        change_summary=record.get("change_summary"),
        config=record["config_json"],
        created_by=record.get("created_by"),
        created_at=created_at.isoformat() if hasattr(created_at, "isoformat") else created_at,
    )


async def _audit_strategy(
    *,
    app_id: str,
    strategy_id: str,
    action: str,
    operator_id: str | None,
    summary: str,
    detail: dict[str, Any] | None = None,
) -> None:
    await record_operation(
        app_id=app_id,
        entity_type="strategy_policy",
        entity_id=strategy_id,
        action=action,
        operator_id=operator_id or "system",
        summary=summary,
        detail=detail,
    )


@router.post("/strategies", response_model=StrategyResponse)
async def create_strategy(
    body: StrategyCreateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    store: StrategyStore = Depends(_get_store),
):
    config = normalize_strategy_config(body.config)
    _validate_config(body.domain, config)
    record = await store.create(
        app_id=body.app_id,
        domain=body.domain.value,
        bundle=body.bundle,
        name=body.name,
        config=config,
        description=body.description,
        owner_id=body.owner_id,
        owner_name=body.owner_name,
        business_owner=body.business_owner,
        goal_summary=body.goal_summary,
        expected_effect=body.expected_effect,
        created_by=x_operator_id,
    )
    await _audit_strategy(
        app_id=body.app_id,
        strategy_id=record["id"],
        action="strategy.create",
        operator_id=x_operator_id,
        summary=f"创建策略「{body.name}」v{record['version']}",
        detail={"domain": body.domain.value, "bundle": body.bundle},
    )
    return _to_response(record)


@router.get("/strategies/schema")
async def get_strategy_schema():
    return schema_catalog()


@router.get("/strategies/templates")
async def list_strategy_templates():
    return {
        "items": STRATEGY_TEMPLATES,
        "disposal_actions": DISPOSAL_ACTIONS,
        "builder_options": STRATEGY_BUILDER_OPTIONS,
        "schema": schema_catalog(),
    }


@router.post("/strategies/build-config")
async def build_strategy_config(body: StrategyBuildConfigRequest):
    try:
        base = build_content_strategy_config(
            action=body.action,
            priority=body.priority,
            priority_tier=body.priority_tier,
            rule_id=body.rule_id,
            field=body.field,
            keywords=body.keywords or None,
            wordlist_key=body.wordlist_key,
            likes_threshold=body.likes_threshold,
            reports_threshold=body.reports_threshold,
            notify_private_message=body.notify_private_message,
            notify_template_key=body.notify_template_key,
            notify_message=body.notify_message,
        )
        scope_payload = body.scope.model_dump() if body.scope else None
        rule_scope_payload = body.rule_scope.model_dump() if body.rule_scope else None
        disp_payload = body.disposition.model_dump() if body.disposition else None
        pipe_payload = body.model_pipeline.model_dump(exclude_none=True) if body.model_pipeline else None
        config = wrap_strategy_config_v2(
            base,
            scope=scope_payload,
            rule_scope=rule_scope_payload,
            disposition=disp_payload,
            model_pipeline=pipe_payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _validate_config(StrategyDomain.CONTENT, config)
    return {"config": config}


@router.get("/strategies")
async def list_strategies(
    app_id: str | None = Query(default=None),
    domain: StrategyDomain | None = Query(default=None),
    status: StrategyStatus | None = Query(default=None),
    store: StrategyStore = Depends(_get_store),
):
    items = await store.list_strategies(
        app_id=app_id,
        domain=domain.value if domain else None,
        status=status.value if status else None,
    )
    return {"items": [_to_response(i) for i in items]}


@router.get("/strategies/{strategy_id}", response_model=StrategyResponse)
async def get_strategy(strategy_id: str, store: StrategyStore = Depends(_get_store)):
    record = await store.get_by_id(strategy_id)
    if not record:
        raise HTTPException(status_code=404, detail="strategy not found")
    return _to_response(record)


@router.get("/strategies/{strategy_id}/impact")
async def get_strategy_impact_detail(
    strategy_id: str,
    app_id: str = Query(...),
):
    try:
        return await get_strategy_impact(app_id, strategy_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/strategies/{strategy_id}/versions")
async def list_strategy_versions(strategy_id: str, store: StrategyStore = Depends(_get_store)):
    existing = await store.get_by_id(strategy_id)
    if not existing:
        raise HTTPException(status_code=404, detail="strategy not found")
    versions = await store.list_versions(strategy_id)
    return {"items": [_version_response(v) for v in versions], "total": len(versions)}


@router.get("/strategies/{strategy_id}/activity")
async def list_strategy_activity(
    strategy_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    store: StrategyStore = Depends(_get_store),
):
    existing = await store.get_by_id(strategy_id)
    if not existing:
        raise HTTPException(status_code=404, detail="strategy not found")
    return await search_audit_logs(
        app_id=existing["app_id"],
        entity_type="strategy_policy",
        entity_id=strategy_id,
        limit=limit,
        offset=offset,
    )


@router.put("/strategies/{strategy_id}", response_model=StrategyResponse)
async def update_strategy(
    strategy_id: str,
    body: StrategyUpdateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    store: StrategyStore = Depends(_get_store),
):
    existing = await store.get_by_id(strategy_id)
    if not existing:
        raise HTTPException(status_code=404, detail="strategy not found")
    if existing["status"] == StrategyStatus.ACTIVE.value and body.config is not None:
        raise HTTPException(status_code=409, detail="cannot update config of active strategy; deactivate first")
    config = normalize_strategy_config(body.config) if body.config is not None else None
    if config is not None:
        _validate_config(StrategyDomain(existing["domain"]), config)
    bump = body.bump_version or config is not None
    record = await store.update(
        strategy_id,
        name=body.name,
        description=body.description,
        owner_id=body.owner_id,
        owner_name=body.owner_name,
        business_owner=body.business_owner,
        goal_summary=body.goal_summary,
        expected_effect=body.expected_effect,
        config=config,
        bump_version=bump,
        change_summary=body.change_summary,
        updated_by=x_operator_id,
    )
    if not record:
        raise HTTPException(status_code=404, detail="strategy not found")
    await _audit_strategy(
        app_id=existing["app_id"],
        strategy_id=strategy_id,
        action="strategy.update",
        operator_id=x_operator_id,
        summary=f"更新策略「{record['name']}」v{record['version']}",
        detail={"bump_version": bump, "change_summary": body.change_summary},
    )
    return _to_response(record)


@router.delete("/strategies/{strategy_id}")
async def delete_strategy(
    strategy_id: str,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    store: StrategyStore = Depends(_get_store),
):
    existing = await store.get_by_id(strategy_id)
    ok = await store.delete(strategy_id)
    if not ok:
        if not existing:
            raise HTTPException(status_code=404, detail="strategy not found")
        raise HTTPException(status_code=409, detail="active strategy cannot be deleted")
    if existing:
        await _audit_strategy(
            app_id=existing["app_id"],
            strategy_id=strategy_id,
            action="strategy.delete",
            operator_id=x_operator_id,
            summary=f"删除策略「{existing['name']}」",
        )
    return {"strategy_id": strategy_id, "status": "deleted"}


@router.post("/strategies/{strategy_id}/activate", response_model=StrategyResponse)
async def activate_strategy_task(
    strategy_id: str,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    store: StrategyStore = Depends(_get_store),
):
    try:
        record = await activate_strategy(store, strategy_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    await _audit_strategy(
        app_id=record["app_id"],
        strategy_id=strategy_id,
        action="strategy.activate",
        operator_id=x_operator_id,
        summary=f"激活策略「{record['name']}」v{record['version']}",
        detail={"domain": record["domain"], "bundle": record["bundle"]},
    )
    return _to_response(record)


@router.post("/strategies/{strategy_id}/deactivate", response_model=StrategyResponse)
async def deactivate_strategy_task(
    strategy_id: str,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    store: StrategyStore = Depends(_get_store),
):
    try:
        record = await deactivate_strategy(store, strategy_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    await _audit_strategy(
        app_id=record["app_id"],
        strategy_id=strategy_id,
        action="strategy.deactivate",
        operator_id=x_operator_id,
        summary=f"停用策略「{record['name']}」",
    )
    return _to_response(record)


def _validate_config(domain: StrategyDomain, config: dict[str, Any]) -> None:
    try:
        validate_strategy_config(domain.value, config)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
