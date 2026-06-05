"""Governance pipeline — CAP-04/06/07/27/33: model pre/QC + scoped rules + queues."""

from cgrc.core.enums import GovernanceDecision, ModelEndpointSlot
from cgrc.services.content_model_service import (
    load_app_integration,
    run_content_pre_review,
    run_content_qc,
)
from cgrc.services.content_store import ContentStore
from cgrc.services.exposure_service import initial_exposure_for_decision
from cgrc.services.governance_merge import merge_governance_hits, model_may_escalate_only
from cgrc.services.governance_result import apply_governance_decision
from cgrc.services.policy_engine import evaluate_content
from cgrc.services.review_service import maybe_enqueue_human_review
from cgrc.services.routing_registry import resolve_policy_bundle
from cgrc.services.strategy_runtime import (
    build_governance_resolution,
    get_active_content_strategy,
    resolve_product_key,
    should_attach_model_hints,
    slot_mode_from_strategy,
)
from cgrc.services.webhook_service import fire_webhook_event
from cgrc.services.tag_store import DatabaseTagStore, get_memory_tag_store, use_database_backend


async def _load_user_tags(app_id: str, user_id: str) -> list[str]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseTagStore(session)
            return await store.list_tags(app_id, user_id)
    return await get_memory_tag_store().list_tags(app_id, user_id)


def _build_context(item: dict, tags: list[str], bundle: str, *, product_key: str | None = None) -> dict:
    payload = item.get("payload") or {}
    text = payload.get("text") if isinstance(payload, dict) else None
    return {
        "app_id": item.get("app_id"),
        "product_key": product_key,
        "content": {**payload, "text": text} if isinstance(payload, dict) else payload,
        "metrics": item.get("metrics") or {},
        "scene": item.get("scene"),
        "user": {
            "user_id": item.get("author_user_id"),
            "tags": tags,
            "policy_bundle": bundle,
        },
    }


def _extract_text(item: dict) -> str:
    payload = item.get("payload") or {}
    if isinstance(payload, dict):
        return str(payload.get("text") or "")
    return ""


def _model_hints_from_steps(model_steps: list[dict]) -> dict | None:
    """Collect model steps for human reviewers; include advisory (non-applied) even when recommendation is pass."""
    hints = []
    for step in model_steps:
        rec = step.get("recommendation")
        if not rec:
            continue
        applied = step.get("applied_decision")
        if rec == "pass" and applied:
            continue
        hints.append(
            {
                "slot": step.get("slot"),
                "label": step.get("label"),
                "recommendation": rec,
                "confidence": step.get("confidence"),
                "reason": step.get("reason"),
                "mode": step.get("mode"),
                "applied_decision": applied,
            }
        )
    return {"steps": hints} if hints else None


async def run_governance_pipeline(store: ContentStore, content_id: str) -> None:
    item = await store.get_by_id(content_id)
    if not item:
        return

    app_id = item["app_id"]
    scene = item.get("scene") or ""
    integration = await load_app_integration(app_id)
    text = _extract_text(item)
    model_steps: list[dict] = []

    tags = await _load_user_tags(app_id, item["author_user_id"])
    bundle = resolve_policy_bundle(tags)
    active_strategy = await get_active_content_strategy(app_id, bundle)
    strategy_config = active_strategy["config"] if active_strategy else {}
    strategy_scope = strategy_config.get("scope") or {}

    product_key = await resolve_product_key(app_id, scene)
    context = _build_context(item, tags, bundle, product_key=product_key)

    pre_mode = slot_mode_from_strategy(strategy_config, ModelEndpointSlot.CONTENT_PRE_REVIEW.value)
    pre_hit, pre_record = await run_content_pre_review(
        app_id=app_id,
        text=text,
        integration=integration,
        slot_mode=pre_mode,
    )
    if pre_record:
        model_steps.append(pre_record.to_dict())

    policy_hit = evaluate_content(context, bundle=bundle, strategy_scope=strategy_scope)
    merged = merge_governance_hits(pre_hit, policy_hit)

    qc_mode = slot_mode_from_strategy(
        strategy_config,
        ModelEndpointSlot.CONTENT_QC.value,
        rule_disposition=merged.disposition,
    )
    qc_hit, qc_record = await run_content_qc(
        app_id=app_id,
        text=text,
        policy_hit=merged,
        integration=integration,
        slot_mode=qc_mode,
    )
    if qc_record:
        model_steps.append(qc_record.to_dict())
    final_hit = model_may_escalate_only(merged, qc_hit)

    pub, auth, exp_tier = apply_governance_decision(final_hit.decision, modifiable=final_hit.modifiable)
    tier_str, weight = initial_exposure_for_decision(final_hit.decision.value, exp_tier)

    disposition = final_hit.disposition or {}
    governance_resolution = build_governance_resolution(
        active_strategy=active_strategy,
        bundle=bundle,
        product_key=product_key,
        scene=scene,
        strategy_scope=strategy_scope,
        context=context,
        hit_rule_id=final_hit.rule_id,
        disposition_action=final_hit.action,
        review_queue_key=disposition.get("review_queue_key") if final_hit.decision == GovernanceDecision.REVIEW else None,
    )
    if final_hit.hit_detail:
        governance_resolution["hit_detail"] = final_hit.hit_detail

    await store.apply_governance_decision(
        content_id,
        public_visibility=pub.value,
        author_visibility=auth.value,
        decision=final_hit.decision.value,
        hit_rule_id=final_hit.rule_id,
        policy_bundle=bundle,
        exposure_tier=tier_str,
        exposure_weight=weight,
        model_steps=model_steps or None,
        governance_resolution=governance_resolution,
    )

    payload = {
        "content_id": content_id,
        "scene": scene,
        "product_key": product_key,
        "governance_decision": final_hit.decision.value,
        "disposition_action": final_hit.action,
        "public_visibility": pub.value,
        "author_visibility": auth.value,
        "exposure_tier": tier_str,
        "exposure_weight": weight,
        "hit_rule_id": final_hit.rule_id,
        "author_user_id": item.get("author_user_id"),
        "model_steps": model_steps,
        "strategy_id": active_strategy["id"] if active_strategy else None,
        "governance_resolution": governance_resolution,
    }
    fire_webhook_event(app_id, "content.governance_completed", payload)

    if final_hit.notify:
        fire_webhook_event(
            app_id,
            "content.disposition_notify",
            {
                **payload,
                "notify_channel": final_hit.notify.get("channel"),
                "notify_template_key": final_hit.notify.get("template_key"),
                "notify_message": final_hit.notify.get("message"),
            },
        )

    if final_hit.decision == GovernanceDecision.REVIEW:
        disposition = final_hit.disposition or {}
        review_queue_key = disposition.get("review_queue_key")
        model_hints = None
        if should_attach_model_hints(strategy_config, ModelEndpointSlot.CONTENT_PRE_REVIEW.value) or model_steps:
            model_hints = _model_hints_from_steps(model_steps)

        task = await maybe_enqueue_human_review(
            content_id=content_id,
            app_id=app_id,
            scene=scene,
            hit_rule_id=final_hit.rule_id,
            policy_bundle=bundle,
            queue_key=review_queue_key,
            model_hints=model_hints,
        )
        if task:
            fire_webhook_event(
                app_id,
                "review.task_created",
                {
                    "review_id": task["id"],
                    "content_id": content_id,
                    "hit_rule_id": final_hit.rule_id,
                    "queue_key": task.get("queue_key"),
                },
            )
