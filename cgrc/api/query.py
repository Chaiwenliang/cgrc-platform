from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from cgrc.core.config import get_settings
from cgrc.services.content_store import DatabaseContentStore, get_memory_store, use_database_backend

router = APIRouter()


class VisibilityResponse(BaseModel):
    content_id: str
    public_visibility: str
    author_visibility: str
    version: int
    governance_status: str
    governance_decision: str | None = None
    hit_rule_id: str | None = None
    policy_bundle: str | None = None
    exposure_tier: str | None = None
    exposure_weight: float | None = None


class ExposureResponse(BaseModel):
    content_id: str
    exposure_tier: str | None = None
    exposure_weight: float | None = None
    metrics: dict[str, Any] = Field(default_factory=dict)
    public_visibility: str


class BatchVisibilityRequest(BaseModel):
    content_ids: list[str]


class BatchExposureRequest(BaseModel):
    content_ids: list[str]


async def _get_store() -> AsyncGenerator:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseContentStore(session)
    else:
        yield get_memory_store()


def _exposure_fields(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "exposure_tier": item.get("exposure_tier"),
        "exposure_weight": item.get("exposure_weight"),
    }


@router.get("/content/{content_id}/visibility", response_model=VisibilityResponse)
async def get_visibility(content_id: str, store=Depends(_get_store)):
    item = await store.get_by_id(content_id)
    if not item:
        raise HTTPException(status_code=404, detail="content not found")
    return VisibilityResponse(
        content_id=content_id,
        public_visibility=item["public_visibility"],
        author_visibility=item["author_visibility"],
        version=item.get("version", 1),
        governance_status=item.get("governance_status", "pending"),
        governance_decision=item.get("governance_decision"),
        hit_rule_id=item.get("hit_rule_id"),
        policy_bundle=item.get("policy_bundle"),
        **_exposure_fields(item),
    )


@router.get("/content/{content_id}/exposure", response_model=ExposureResponse)
async def get_exposure(content_id: str, store=Depends(_get_store)):
    item = await store.get_by_id(content_id)
    if not item:
        raise HTTPException(status_code=404, detail="content not found")
    return ExposureResponse(
        content_id=content_id,
        exposure_tier=item.get("exposure_tier"),
        exposure_weight=item.get("exposure_weight"),
        metrics=item.get("metrics") or {},
        public_visibility=item["public_visibility"],
    )


@router.post("/content/batch-visibility")
async def batch_visibility(body: BatchVisibilityRequest, store=Depends(_get_store)):
    items = []
    for cid in body.content_ids:
        item = await store.get_by_id(cid)
        if item:
            items.append(
                {
                    "content_id": cid,
                    "public_visibility": item["public_visibility"],
                    "author_visibility": item["author_visibility"],
                    "version": item.get("version", 1),
                    "governance_status": item.get("governance_status", "pending"),
                    "governance_decision": item.get("governance_decision"),
                    "hit_rule_id": item.get("hit_rule_id"),
                    "policy_bundle": item.get("policy_bundle"),
                    **_exposure_fields(item),
                }
            )
    return {"items": items}


@router.post("/content/batch-exposure")
async def batch_exposure(body: BatchExposureRequest, store=Depends(_get_store)):
    items = []
    for cid in body.content_ids:
        item = await store.get_by_id(cid)
        if item:
            items.append(
                {
                    "content_id": cid,
                    "exposure_tier": item.get("exposure_tier"),
                    "exposure_weight": item.get("exposure_weight"),
                    "metrics": item.get("metrics") or {},
                    "public_visibility": item["public_visibility"],
                }
            )
    return {"items": items}


@router.get("/system/storage")
async def get_storage_info():
    settings = get_settings()
    url = settings.database.resolved_url()
    safe_url = url.split("@")[-1] if "@" in url else url
    return {
        "environment": settings.environment,
        "storage_backend": settings.storage.backend.value,
        "database_driver": settings.database.driver.value,
        "database_target": safe_url,
        "redis_enabled": settings.redis.enabled,
        "config_source": "yaml+env",
        "ui_configurable": False,
        "note": "Phase 2: Admin UI 将写入 system_settings 并支持连接测试",
    }
