"""Metrics ingest and exposure update — CAP-07."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from cgrc.core.enums import GovernanceDecision
from cgrc.services.content_store import DatabaseContentStore, get_memory_store, use_database_backend
from cgrc.services.exposure_service import recalculate_exposure
from cgrc.services.webhook_service import fire_webhook_event

router = APIRouter()


class MetricsReportRequest(BaseModel):
    app_id: str
    content_id: str
    metrics: dict[str, Any] = Field(default_factory=dict)


class MetricsReportResponse(BaseModel):
    content_id: str
    exposure_tier: str
    exposure_weight: float
    updated: bool


async def _get_store() -> AsyncGenerator:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseContentStore(session)
    else:
        yield get_memory_store()


@router.post("/metrics/report", response_model=MetricsReportResponse)
async def report_metrics(body: MetricsReportRequest, store=Depends(_get_store)):
    item = await store.get_by_id(body.content_id)
    if not item or item.get("app_id") != body.app_id:
        raise HTTPException(status_code=404, detail="content not found")

    tier, weight, _ = recalculate_exposure(
        current_tier=item.get("exposure_tier"),
        governance_decision=item.get("governance_decision"),
        metrics=body.metrics,
    )
    await store.update_exposure(body.content_id, tier=tier, weight=weight, metrics=body.metrics)
    fire_webhook_event(
        body.app_id,
        "content.exposure_changed",
        {
            "content_id": body.content_id,
            "exposure_tier": tier,
            "exposure_weight": weight,
            "metrics": body.metrics,
            "public_visibility": item["public_visibility"],
        },
    )
    return MetricsReportResponse(
        content_id=body.content_id,
        exposure_tier=tier,
        exposure_weight=weight,
        updated=True,
    )
