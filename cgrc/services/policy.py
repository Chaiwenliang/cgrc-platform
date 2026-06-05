from __future__ import annotations

from dataclasses import dataclass
from typing import Any

ACTION_LABELS = {
    "review": "送人审",
    "block": "拦截",
    "block_modifiable": "拦截（可修改）",
    "pass": "放行",
    "demote": "降权",
    "fold": "折叠",
    "author_only": "仅作者可见",
}

DECISION_LABELS = {
    "review": "送人审",
    "block": "拦截",
    "pass": "放行",
    "demote": "降权",
    "fold": "折叠",
    "author_only": "仅作者可见",
}


@dataclass
class Rule:
    rule_id: str
    priority: int
    conditions: dict[str, Any]
    action: str
    notify: dict[str, Any] | None = None
    priority_tier: str | None = None
    scope: dict[str, Any] | None = None
    disposition: dict[str, Any] | None = None


def rule_from_dict(item: dict[str, Any]) -> Rule:
    notify = item.get("notify")
    if notify is not None and not isinstance(notify, dict):
        notify = None
    scope = item.get("scope") if isinstance(item.get("scope"), dict) else None
    disposition = item.get("disposition") if isinstance(item.get("disposition"), dict) else None
    return Rule(
        rule_id=str(item["rule_id"]),
        priority=int(item["priority"]),
        conditions=item["conditions"],
        action=str(item["action"]),
        notify=notify,
        priority_tier=item.get("priority_tier"),
        scope=scope,
        disposition=disposition,
    )


def _field_value(context: dict[str, Any], field_path: str) -> Any:
    value: Any = context
    for part in field_path.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(part)
        if value is None:
            return None
    return value


def _eval_leaf(condition: dict[str, Any], context: dict[str, Any]) -> bool:
    field_path = condition.get("field", "")
    cmp = condition.get("cmp")
    expected = condition.get("value")
    value = _field_value(context, field_path)
    if value is None:
        return False

    if cmp == "contains":
        return str(expected) in str(value)
    if cmp == "contains_wordlist":
        from cgrc.services.wordlist_registry import get_words

        app_id = context.get("app_id")
        words = get_words(app_id, str(expected))
        text = str(value)
        return any(w in text for w in words)
    if cmp == "eq":
        return value == expected
    if cmp == "gte":
        try:
            return float(value) >= float(expected)
        except (TypeError, ValueError):
            return False
    if cmp == "in":
        return value in expected
    return False


def _eval_node(node: dict[str, Any], context: dict[str, Any]) -> bool:
    if "field" in node and "items" not in node:
        return _eval_leaf(node, context)
    op = node.get("op", "and")
    items = node.get("items", [])
    results = [
        _eval_node(i, context) if ("items" in i or ("field" in i and "cmp" in i and len(i) > 2)) else _eval_leaf(i, context)
        for i in items
    ]
    if not items and "field" in node:
        return _eval_leaf(node, context)
    if op == "and":
        return all(results)
    if op == "or":
        return any(results)
    return False


def _explain_leaf(condition: dict[str, Any], context: dict[str, Any]) -> dict[str, Any] | None:
    if not _eval_leaf(condition, context):
        return None
    field_path = condition.get("field", "")
    cmp = condition.get("cmp")
    expected = condition.get("value")
    value = _field_value(context, field_path)
    text = str(value or "")

    if cmp == "contains":
        term = str(expected)
        return {
            "match_type": "keyword",
            "match_field": field_path,
            "match_source": "keyword",
            "match_key": term,
            "matched_terms": [term] if term in text else [],
        }
    if cmp == "contains_wordlist":
        from cgrc.services.wordlist_registry import get_words

        app_id = context.get("app_id")
        list_key = str(expected)
        words = get_words(app_id, list_key)
        matched = [w for w in words if w in text]
        return {
            "match_type": "wordlist",
            "match_field": field_path,
            "match_source": "wordlist",
            "match_key": list_key,
            "matched_terms": matched,
        }
    if cmp == "eq":
        return {
            "match_type": "eq",
            "match_field": field_path,
            "match_source": "field",
            "match_key": str(expected),
            "matched_terms": [str(expected)],
        }
    return {
        "match_type": str(cmp or "unknown"),
        "match_field": field_path,
        "match_source": "rule",
        "match_key": str(expected),
        "matched_terms": [],
    }


def _explain_node(node: dict[str, Any], context: dict[str, Any]) -> dict[str, Any] | None:
    if "field" in node and "items" not in node:
        return _explain_leaf(node, context)
    items = node.get("items") or []
    if not items and "field" in node:
        return _explain_leaf(node, context)
    for item in items:
        detail = _explain_node(item, context) if ("items" in item or len(item) > 2) else _explain_leaf(item, context)
        if detail:
            return detail
    return None


def explain_rule_hit(rule: Rule, context: dict[str, Any], *, decision: str | None = None) -> dict[str, Any]:
    trigger = _explain_node(rule.conditions, context) or {}
    action = rule.action
    action_label = ACTION_LABELS.get(action, action)
    decision_value = decision or action
    decision_label = DECISION_LABELS.get(decision_value, decision_value)

    matched_terms = trigger.get("matched_terms") or []
    match_source = trigger.get("match_source")
    match_key = trigger.get("match_key")

    if match_source == "wordlist":
        cause = f"正文命中词表 {match_key} 中的「{'、'.join(matched_terms[:3])}」" if matched_terms else f"正文命中词表 {match_key}"
    elif match_source == "keyword":
        cause = f"正文包含关键词「{match_key}」"
    elif match_source == "field":
        cause = f"{trigger.get('match_field')} = {match_key}"
    else:
        cause = f"满足规则 {rule.rule_id} 条件"

    summary = f"{cause} → 规则 {rule.rule_id} → {action_label}"
    return {
        "hit_rule_id": rule.rule_id,
        "match_type": trigger.get("match_type"),
        "match_field": trigger.get("match_field"),
        "match_source": match_source,
        "match_key": match_key,
        "matched_terms": matched_terms,
        "rule_action": action,
        "rule_action_label": action_label,
        "triggered_decision": decision_value,
        "triggered_decision_label": decision_label,
        "summary": summary,
    }


def match_rules(
    rules: list[Rule],
    context: dict[str, Any],
    *,
    strategy_scope: dict[str, Any] | None = None,
) -> Rule | None:
    from cgrc.services.strategy_schema import context_matches_scope, rule_effective_scope

    base_scope = strategy_scope or {}
    for rule in sorted(rules, key=lambda r: r.priority):
        scope = rule_effective_scope(
            {"scope": rule.scope} if rule.scope else {},
            base_scope,
        )
        if not context_matches_scope(context, scope):
            continue
        if _eval_node(rule.conditions, context):
            return rule
    return None
