"""Appeal submission pipeline — strategy queues + model slots (CAP-33)."""

from __future__ import annotations

from typing import Any

from cgrc.core.enums import AppealStatus, AppealType, ModelEndpointSlot
from cgrc.services.appeal import run_machine_review, should_auto_route_to_human
from cgrc.services.appeal_machine_config import load_appeal_machine_config
from cgrc.services.appeal_model_service import run_appeal_pre_review, run_appeal_qc
from cgrc.services.content_model_service import load_app_integration
from cgrc.services.governance_pipeline import _model_hints_from_steps
from cgrc.services.routing_registry import resolve_policy_bundle
from cgrc.services.strategy_runtime import (
    get_active_content_strategy,
    resolve_appeal_queue_key,
    resolve_product_key,
    should_attach_model_hints,
    slot_mode_from_strategy,
)
from cgrc.services.strategy_schema import context_matches_scope


async def process_appeal_machine_review(
    *,
    app_id: str,
    appeal_type: str,
    target_id: str,
    reason: str,
    user_tags: list[str] | None = None,
    content: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Run appeal pre-review / QC per active content strategy; fall back to legacy machine config.
    Returns keys: recommendation, confidence, route, status, extra (queue_key, model_hints, ...).
    """
    tags = user_tags or []
    bundle = resolve_policy_bundle(tags)
    scene = ""
    product_key: str | None = None
    hit_rule_id: str | None = None

    if appeal_type == AppealType.CONTENT.value and content:
        bundle = content.get("policy_bundle") or bundle
        scene = str(content.get("scene") or "")
        hit_rule_id = content.get("hit_rule_id")
        product_key = await resolve_product_key(app_id, scene)
    else:
        scene = appeal_type

    active = await get_active_content_strategy(app_id, bundle)
    strategy_config = active["config"] if active else {}
    strategy_scope = strategy_config.get("scope") or {}
    context = {
        "app_id": app_id,
        "scene": scene,
        "product_key": product_key,
        "appeal_type": appeal_type,
    }
    scope_matched = context_matches_scope(context, strategy_scope)

    integration = await load_app_integration(app_id)
    pre_mode = slot_mode_from_strategy(strategy_config, ModelEndpointSlot.APPEAL_PRE_REVIEW.value)
    model_steps: list[dict] = []

    pre_rec, pre_conf, pre_route, pre_record = await run_appeal_pre_review(
        app_id=app_id,
        reason=reason,
        integration=integration,
        slot_mode=pre_mode,
        appeal_type=appeal_type,
        target_id=target_id,
    )
    if pre_record:
        model_steps.append(pre_record.to_dict())

    qc_mode = slot_mode_from_strategy(strategy_config, ModelEndpointSlot.APPEAL_QC.value)
    qc_record = await run_appeal_qc(
        app_id=app_id,
        reason=reason,
        pre_recommendation=pre_rec,
        integration=integration,
        slot_mode=qc_mode,
    )
    if qc_record:
        model_steps.append(qc_record.to_dict())

    machine_cfg = await load_appeal_machine_config(app_id)
    legacy_rec, legacy_conf = run_machine_review(reason=reason, machine_config=machine_cfg)

    if pre_mode == "inherit" or pre_mode == "off":
        recommendation, confidence = legacy_rec, legacy_conf
        route = should_auto_route_to_human(recommendation, confidence, machine_config=machine_cfg)
    elif pre_mode == "enforce":
        recommendation, confidence = pre_rec, pre_conf
        if pre_route == "auto_reject":
            route = "auto_reject"
        elif qc_record and qc_mode == "enforce" and qc_record.recommendation == "reject":
            route = "auto_reject"
            recommendation, confidence = qc_record.recommendation, qc_record.confidence
        else:
            route = "human_required"
    else:
        recommendation, confidence = legacy_rec, legacy_conf
        route = should_auto_route_to_human(recommendation, confidence, machine_config=machine_cfg)

    if route == "auto_reject":
        final_status = AppealStatus.REJECTED
    else:
        final_status = AppealStatus.PENDING_HUMAN

    queue_key = resolve_appeal_queue_key(
        strategy_config,
        appeal_type=appeal_type,
        scene=scene,
        product_key=product_key,
        hit_rule_id=hit_rule_id,
    )

    model_hints = None
    if should_attach_model_hints(strategy_config, ModelEndpointSlot.APPEAL_PRE_REVIEW.value) or model_steps:
        model_hints = _model_hints_from_steps(model_steps)

    extra: dict[str, Any] = {
        "queue_key": queue_key,
        "policy_bundle": bundle,
        "model_hints": model_hints,
        "strategy_id": active["id"] if active else None,
        "scope_matched": scope_matched,
        "product_key": product_key,
        "scene": scene,
    }

    return {
        "recommendation": recommendation,
        "confidence": confidence,
        "route": route,
        "status": final_status,
        "extra": extra,
    }
