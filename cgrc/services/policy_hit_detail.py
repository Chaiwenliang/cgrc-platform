"""Resolve persisted or reconstructed policy hit explanation for review UI."""

from __future__ import annotations

from typing import Any

from cgrc.services.dashboard_service import _governance_meta
from cgrc.services.policy import explain_rule_hit
from cgrc.services.policy_registry import get_rules_for_bundle


def _payload_text(item: dict[str, Any]) -> str:
    payload = item.get("payload") or {}
    if isinstance(payload, dict):
        return str(payload.get("text") or "")
    return ""


def _build_context(item: dict[str, Any]) -> dict[str, Any]:
    payload = item.get("payload") if isinstance(item.get("payload"), dict) else {}
    text = _payload_text(item)
    return {
        "app_id": item.get("app_id"),
        "scene": item.get("scene"),
        "product_key": None,
        "content": {**payload, "text": text} if isinstance(payload, dict) else {"text": text},
        "metrics": item.get("metrics") or {},
        "user": {
            "user_id": item.get("author_user_id"),
            "tags": [],
            "policy_bundle": item.get("policy_bundle") or "default",
        },
    }


def resolve_hit_detail(item: dict[str, Any]) -> dict[str, Any] | None:
    meta = _governance_meta(item)
    resolution = meta.get("governance_resolution")
    if isinstance(resolution, dict) and isinstance(resolution.get("hit_detail"), dict):
        return resolution["hit_detail"]
    if isinstance(meta.get("hit_detail"), dict):
        return meta["hit_detail"]

    rule_id = item.get("hit_rule_id")
    if not rule_id:
        return None

    bundle = item.get("policy_bundle") or "default"
    rules = get_rules_for_bundle(str(bundle))
    rule = next((r for r in rules if r.rule_id == rule_id), None)
    if not rule:
        decision = item.get("governance_decision")
        return {
            "hit_rule_id": rule_id,
            "triggered_decision": decision,
            "triggered_decision_label": decision,
            "summary": f"命中规则 {rule_id} → {decision or '—'}",
        }

    context = _build_context(item)
    return explain_rule_hit(rule, context, decision=item.get("governance_decision"))
