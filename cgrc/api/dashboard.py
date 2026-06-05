"""Dashboard analytics APIs — CAP-13 / CAP-15 drill-down."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response

from cgrc.core.enums import GovernanceDecision, PublicVisibility, Scene
from cgrc.services.dashboard_service import (
    build_dashboard_summary,
    export_content_drilldown_csv,
    get_content_trace,
    list_content_drilldown,
    list_recent_activity,
    list_registration_drilldown,
    list_webhook_drilldown,
    list_wordlist_drilldown,
)
from cgrc.services.strategy_impact_service import list_strategy_impacts

router = APIRouter()


@router.get("/dashboard/summary")
async def get_dashboard_summary(app_id: str = Query(..., description="业务 App ID")):
    return await build_dashboard_summary(app_id)


@router.get("/dashboard/content")
async def get_content_drilldown(
    app_id: str = Query(...),
    governance_decision: GovernanceDecision | None = Query(default=None),
    public_visibility: PublicVisibility | None = Query(default=None),
    scene: Scene | None = Query(default=None),
    governance_status: str | None = Query(default=None),
    exposure_tier: str | None = Query(default=None),
    q: str | None = Query(default=None, description="关键词：内容ID/业务ID/作者/摘要/trace/rule"),
    content_id: str | None = Query(default=None),
    biz_content_id: str | None = Query(default=None),
    author_user_id: str | None = Query(default=None),
    trace_id: str | None = Query(default=None),
    hit_rule_id: str | None = Query(default=None),
    policy_bundle: str | None = Query(default=None),
    strategy_id: str | None = Query(default=None, description="策略 ID 或名称片段"),
    created_from: str | None = Query(default=None, description="创建日期起 YYYY-MM-DD"),
    created_to: str | None = Query(default=None, description="创建日期止 YYYY-MM-DD"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    return await list_content_drilldown(
        app_id=app_id,
        governance_decision=governance_decision.value if governance_decision else None,
        public_visibility=public_visibility.value if public_visibility else None,
        scene=scene.value if scene else None,
        governance_status=governance_status,
        exposure_tier=exposure_tier,
        q=q,
        content_id=content_id,
        biz_content_id=biz_content_id,
        author_user_id=author_user_id,
        trace_id=trace_id,
        hit_rule_id=hit_rule_id,
        policy_bundle=policy_bundle,
        strategy_id=strategy_id,
        created_from=created_from,
        created_to=created_to,
        limit=limit,
        offset=offset,
    )


@router.get("/dashboard/content/export")
async def export_content_drilldown(
    app_id: str = Query(...),
    governance_decision: GovernanceDecision | None = Query(default=None),
    public_visibility: PublicVisibility | None = Query(default=None),
    scene: Scene | None = Query(default=None),
    governance_status: str | None = Query(default=None),
    exposure_tier: str | None = Query(default=None),
    q: str | None = Query(default=None),
    content_id: str | None = Query(default=None),
    biz_content_id: str | None = Query(default=None),
    author_user_id: str | None = Query(default=None),
    trace_id: str | None = Query(default=None),
    hit_rule_id: str | None = Query(default=None),
    policy_bundle: str | None = Query(default=None),
    strategy_id: str | None = Query(default=None),
    created_from: str | None = Query(default=None),
    created_to: str | None = Query(default=None),
    limit: int = Query(default=2000, ge=1, le=5000),
):
    csv_text = await export_content_drilldown_csv(
        app_id=app_id,
        governance_decision=governance_decision.value if governance_decision else None,
        public_visibility=public_visibility.value if public_visibility else None,
        scene=scene.value if scene else None,
        governance_status=governance_status,
        exposure_tier=exposure_tier,
        q=q,
        content_id=content_id,
        biz_content_id=biz_content_id,
        author_user_id=author_user_id,
        trace_id=trace_id,
        hit_rule_id=hit_rule_id,
        policy_bundle=policy_bundle,
        strategy_id=strategy_id,
        created_from=created_from,
        created_to=created_to,
        limit=limit,
    )
    filename = f"content_{app_id}.csv"
    return Response(
        content=csv_text,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/dashboard/content/{content_id}/trace")
async def get_content_governance_trace(
    content_id: str,
    app_id: str = Query(...),
):
    try:
        return await get_content_trace(app_id, content_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/dashboard/activity")
async def get_dashboard_activity(
    app_id: str = Query(...),
    limit: int = Query(default=30, ge=1, le=100),
):
    return await list_recent_activity(app_id, limit=limit)


@router.get("/dashboard/webhooks")
async def get_webhook_drilldown(
    app_id: str = Query(...),
    status: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
):
    return await list_webhook_drilldown(app_id, status=status, limit=limit)


@router.get("/dashboard/registrations")
async def get_registration_drilldown(
    app_id: str = Query(...),
    limit: int = Query(default=50, ge=1, le=200),
):
    return await list_registration_drilldown(app_id, limit=limit)


@router.get("/dashboard/wordlists")
async def get_wordlist_drilldown(
    app_id: str = Query(...),
    limit: int = Query(default=50, ge=1, le=200),
):
    return await list_wordlist_drilldown(app_id, limit=limit)


@router.get("/dashboard/strategies")
async def get_dashboard_strategy_impacts(app_id: str = Query(...)):
    return await list_strategy_impacts(app_id)
