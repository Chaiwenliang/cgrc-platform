"""Build strategy config from form options — CAP-21 / CAP-24."""

from __future__ import annotations

from typing import Any

from cgrc.services.policy_engine import CONTENT_RULE_ACTIONS
from cgrc.services.strategy_schema import default_model_pipeline, normalize_strategy_config

PRIORITY_TIERS: list[dict[str, Any]] = [
    {"tier": "P0", "label": "P0 最高", "priority": 1, "hint": "安全/合规红线，最先匹配"},
    {"tier": "P1", "label": "P1 高", "priority": 10, "hint": "高风险拦截与送人审"},
    {"tier": "P2", "label": "P2 中", "priority": 50, "hint": "常规内容策略"},
    {"tier": "P3", "label": "P3 低", "priority": 100, "hint": "观察/兜底策略"},
]

NOTIFY_TEMPLATES: list[dict[str, str]] = [
    {"key": "disposition_block", "label": "拦截通知"},
    {"key": "disposition_review", "label": "送人审通知"},
    {"key": "disposition_demote", "label": "下沉通知"},
    {"key": "disposition_fold", "label": "折叠通知"},
    {"key": "disposition_author_only", "label": "仅自见通知"},
]

ACTIONS_SUPPORTING_NOTIFY = frozenset({"block", "review", "demote", "fold", "author_only", "block_modifiable"})


def priority_from_tier(tier: str | None, *, fallback: int = 50) -> int:
    if not tier:
        return fallback
    for row in PRIORITY_TIERS:
        if row["tier"] == tier:
            return int(row["priority"])
    return fallback


def _keyword_conditions(*, field: str, keywords: list[str]) -> dict[str, Any]:
    cleaned = [k.strip() for k in keywords if k and k.strip()]
    if not cleaned:
        raise ValueError("keywords must not be empty")
    if len(cleaned) == 1:
        return {"field": field, "cmp": "contains", "value": cleaned[0]}
    return {
        "op": "or",
        "items": [{"field": field, "cmp": "contains", "value": kw} for kw in cleaned],
    }


def _merge_conditions(parts: list[dict[str, Any]]) -> dict[str, Any]:
    cleaned = [p for p in parts if p]
    if not cleaned:
        raise ValueError("at least one match condition is required")
    if len(cleaned) == 1:
        return cleaned[0]
    return {"op": "and", "items": cleaned}


def rule_ids_from_config(config: dict[str, Any]) -> list[str]:
    return [str(r["rule_id"]) for r in config.get("rules", []) if r.get("rule_id")]


def build_content_strategy_config(
    *,
    action: str,
    priority: int | None = None,
    priority_tier: str | None = None,
    rule_id: str | None = None,
    field: str = "content.text",
    keywords: list[str] | None = None,
    wordlist_key: str | None = None,
    likes_threshold: int | None = None,
    reports_threshold: int | None = None,
    notify_private_message: bool = False,
    notify_template_key: str | None = None,
    notify_message: str | None = None,
) -> dict[str, Any]:
    if action not in CONTENT_RULE_ACTIONS:
        raise ValueError(f"unsupported action: {action}")

    pri = priority if priority is not None else priority_from_tier(priority_tier)
    match_parts: list[dict[str, Any]] = []
    if wordlist_key:
        match_parts.append({"field": field, "cmp": "contains_wordlist", "value": wordlist_key})
    elif keywords:
        match_parts.append(_keyword_conditions(field=field, keywords=keywords))
    else:
        raise ValueError("keywords or wordlist_key is required")

    if likes_threshold is not None and likes_threshold > 0:
        match_parts.append({"field": "metrics.likes", "cmp": "gte", "value": likes_threshold})
    if reports_threshold is not None and reports_threshold > 0:
        match_parts.append({"field": "metrics.reports", "cmp": "gte", "value": reports_threshold})

    conditions = _merge_conditions(match_parts)
    tier = priority_tier or next((t["tier"] for t in PRIORITY_TIERS if t["priority"] == pri), "P2")
    rid = rule_id or f"builder-{action}-{tier.lower()}"

    rule: dict[str, Any] = {
        "rule_id": rid,
        "priority": pri,
        "priority_tier": tier,
        "conditions": conditions,
        "action": action,
    }
    if notify_private_message and action in ACTIONS_SUPPORTING_NOTIFY:
        rule["notify"] = {
            "channel": "private_message",
            "template_key": notify_template_key or f"disposition_{action}",
            "message": notify_message or "",
        }
    return wrap_strategy_config_v2({"rules": [rule]})


def wrap_strategy_config_v2(
    base: dict[str, Any],
    *,
    scope: dict[str, Any] | None = None,
    rule_scope: dict[str, Any] | None = None,
    disposition: dict[str, Any] | None = None,
    model_pipeline: dict[str, Any] | None = None,
) -> dict[str, Any]:
    out = normalize_strategy_config(base)
    if scope:
        out["scope"] = {
            "product_keys": list(scope.get("product_keys") or []),
            "scenes": list(scope.get("scenes") or []),
        }
    if model_pipeline:
        merged = default_model_pipeline()
        for slot_key, slot_cfg in model_pipeline.items():
            if isinstance(slot_cfg, dict):
                merged[slot_key] = {**merged.get(slot_key, {}), **slot_cfg}
        out["model_pipeline"] = merged
    rules = out.get("rules") or []
    if rules and (rule_scope or disposition):
        rule = dict(rules[0])
        if rule_scope:
            rule["scope"] = {
                "product_keys": list(rule_scope.get("product_keys") or []),
                "scenes": list(rule_scope.get("scenes") or []),
            }
        if disposition:
            rule["disposition"] = {
                "review_queue_key": disposition.get("review_queue_key"),
                "appeal_queue_key": disposition.get("appeal_queue_key"),
                "qc_mode": disposition.get("qc_mode") or "inherit",
            }
        out["rules"] = [rule, *rules[1:]]
    return out


def find_wordlist_keys(config: dict[str, Any]) -> set[str]:
    keys: set[str] = set()
    for rule in config.get("rules", []):
        keys.update(_scan_conditions(rule.get("conditions") or {}))
    return keys


def _scan_conditions(node: dict[str, Any]) -> set[str]:
    keys: set[str] = set()
    if node.get("cmp") == "contains_wordlist" and node.get("value"):
        keys.add(str(node["value"]))
    for item in node.get("items") or []:
        if isinstance(item, dict):
            keys.update(_scan_conditions(item))
    return keys
