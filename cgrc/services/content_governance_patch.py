"""人工修正内容治理结论 — 平台/业务管理员."""

from __future__ import annotations

from typing import Any

from cgrc.core.enums import ExposureTier, GovernanceDecision, GovernanceStatus, PublicVisibility
from cgrc.services.audit_service import record_operation
from cgrc.services.content_store import DatabaseContentStore, get_memory_store
from cgrc.services.dashboard_service import _content_detail, _open_store
from cgrc.services.governance_result import apply_governance_decision


async def patch_content_governance(
    *,
    app_id: str,
    content_id: str,
    operator: dict[str, Any],
    governance_decision: str | None = None,
    public_visibility: str | None = None,
    exposure_tier: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    async with _open_store(DatabaseContentStore, get_memory_store) as content_store:
        item = await content_store.get_by_id(content_id)
    if not item or item.get("app_id") != app_id:
        raise KeyError("content not found")

    before = _content_detail(item)
    decision_str = governance_decision or item.get("governance_decision") or GovernanceDecision.PASS.value
    try:
        decision = GovernanceDecision(decision_str)
    except ValueError as exc:
        raise ValueError(f"invalid governance_decision: {decision_str}") from exc

    pub, auth, exp = apply_governance_decision(decision)
    if public_visibility:
        pub = PublicVisibility(public_visibility)
    if exposure_tier:
        exp = ExposureTier(exposure_tier)

    async with _open_store(DatabaseContentStore, get_memory_store) as content_store:
        await content_store.apply_governance_decision(
            content_id,
            public_visibility=pub.value,
            author_visibility=auth.value,
            decision=decision.value,
            hit_rule_id=item.get("hit_rule_id"),
            policy_bundle=item.get("policy_bundle"),
            exposure_tier=exp.value,
        )
        await content_store.update_governance_status(content_id, GovernanceStatus.COMPLETED)
        updated = await content_store.get_by_id(content_id)

    operator_id = str(operator.get("reviewer_id") or operator.get("id") or "unknown")
    operator_name = operator.get("display_name")
    await record_operation(
        app_id=app_id,
        entity_type="content",
        entity_id=content_id,
        action="content_governance_patch",
        operator_id=operator_id,
        operator_name=operator_name,
        summary=f"人工修正治理结论为 {decision.value}",
        detail={
            "content_id": content_id,
            "before": {
                "governance_decision": before.get("governance_decision"),
                "public_visibility": before.get("public_visibility"),
                "exposure_tier": before.get("exposure_tier"),
            },
            "after": {
                "governance_decision": decision.value,
                "public_visibility": pub.value,
                "exposure_tier": exp.value,
            },
            "note": note,
        },
    )
    return {"content": _content_detail(updated or item)}
