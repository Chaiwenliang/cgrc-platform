"""Strategy config v2 schema — CAP-33: scope, disposition, model pipeline."""

from __future__ import annotations

from typing import Any

from cgrc.core.enums import ModelEndpointSlot
from cgrc.services.policy_engine import CONTENT_RULE_ACTIONS

SCHEMA_VERSION = 2

MODEL_MODES = frozenset({"inherit", "off", "advisory", "enforce"})
QC_MODES = frozenset({"inherit", "off", "model", "human", "model_advisory"})

DISPOSITION_ACTIONS = frozenset({"review", "block", "block_modifiable", "demote", "fold", "author_only"})

DEFAULT_MODEL_PIPELINE: dict[str, dict[str, Any]] = {
    ModelEndpointSlot.CONTENT_PRE_REVIEW.value: {"mode": "inherit", "attach_to_human": True},
    ModelEndpointSlot.CONTENT_QC.value: {"mode": "inherit"},
    ModelEndpointSlot.APPEAL_PRE_REVIEW.value: {"mode": "inherit", "attach_to_human": True},
    ModelEndpointSlot.APPEAL_QC.value: {"mode": "inherit"},
}

DEFAULT_SCOPE: dict[str, Any] = {"product_keys": [], "scenes": []}


def default_model_pipeline() -> dict[str, dict[str, Any]]:
    return {k: dict(v) for k, v in DEFAULT_MODEL_PIPELINE.items()}


def normalize_strategy_config(config: dict[str, Any]) -> dict[str, Any]:
    """Ensure v2 fields exist; preserve rules and legacy-only configs."""
    if not config:
        return {"schema_version": SCHEMA_VERSION, "scope": dict(DEFAULT_SCOPE), "model_pipeline": default_model_pipeline(), "rules": []}
    out = dict(config)
    if out.get("schema_version") != SCHEMA_VERSION:
        out["schema_version"] = SCHEMA_VERSION
    scope = out.get("scope")
    if not isinstance(scope, dict):
        scope = dict(DEFAULT_SCOPE)
    out["scope"] = {
        "product_keys": list(scope.get("product_keys") or []),
        "scenes": list(scope.get("scenes") or []),
    }
    pipe = out.get("model_pipeline")
    if not isinstance(pipe, dict):
        pipe = {}
    normalized_pipe = default_model_pipeline()
    for slot_key in normalized_pipe:
        raw = pipe.get(slot_key) if isinstance(pipe.get(slot_key), dict) else {}
        normalized_pipe[slot_key] = {
            "mode": raw.get("mode") or normalized_pipe[slot_key]["mode"],
            "attach_to_human": bool(raw.get("attach_to_human", normalized_pipe[slot_key].get("attach_to_human", False))),
        }
    out["model_pipeline"] = normalized_pipe
    rules = out.get("rules")
    if not isinstance(rules, list):
        out["rules"] = []
    else:
        out["rules"] = [_normalize_rule(r) for r in rules]
    return out


def _normalize_rule(rule: dict[str, Any]) -> dict[str, Any]:
    r = dict(rule)
    scope = r.get("scope")
    if isinstance(scope, dict):
        r["scope"] = {
            "product_keys": list(scope.get("product_keys") or []),
            "scenes": list(scope.get("scenes") or []),
        }
    disp = r.get("disposition")
    if isinstance(disp, dict):
        r["disposition"] = {
            "review_queue_key": disp.get("review_queue_key") or None,
            "appeal_queue_key": disp.get("appeal_queue_key") or None,
            "qc_mode": disp.get("qc_mode") or "inherit",
        }
    return r


def validate_strategy_config(domain: str, config: dict[str, Any]) -> None:
    normalized = normalize_strategy_config(config)
    if domain in ("content", "register"):
        rules = normalized.get("rules")
        if not isinstance(rules, list) or not rules:
            raise ValueError("config.rules must be a non-empty list")
        for rule in rules:
            _validate_rule(rule)
    elif domain == "routing":
        mapping = normalized.get("tag_to_bundle")
        if not isinstance(mapping, dict) or not mapping:
            raise ValueError("config.tag_to_bundle must be a non-empty object")
    else:
        raise ValueError(f"unsupported strategy domain: {domain}")


def _validate_rule(rule: dict[str, Any]) -> None:
    for key in ("rule_id", "priority", "conditions", "action"):
        if key not in rule:
            raise ValueError(f"rule missing field: {key}")
    if rule["action"] not in CONTENT_RULE_ACTIONS:
        raise ValueError(f"unsupported rule action: {rule['action']}")
    scope = rule.get("scope")
    if scope is not None and not isinstance(scope, dict):
        raise ValueError("rule.scope must be an object")
    disp = rule.get("disposition")
    if disp is not None:
        if not isinstance(disp, dict):
            raise ValueError("rule.disposition must be an object")
        qc = disp.get("qc_mode")
        if qc and qc not in QC_MODES:
            raise ValueError(f"invalid disposition.qc_mode: {qc}")
    pipe = rule.get("model_pipeline")
    if pipe is not None and isinstance(pipe, dict):
        for slot_key, slot_cfg in pipe.items():
            if isinstance(slot_cfg, dict) and slot_cfg.get("mode") not in MODEL_MODES:
                raise ValueError(f"invalid model_pipeline.{slot_key}.mode")


def rule_effective_scope(rule: dict[str, Any], strategy_scope: dict[str, Any]) -> dict[str, Any]:
    rule_scope = rule.get("scope") if isinstance(rule.get("scope"), dict) else {}
    products = rule_scope.get("product_keys") or strategy_scope.get("product_keys") or []
    scenes = rule_scope.get("scenes") or strategy_scope.get("scenes") or []
    return {"product_keys": list(products), "scenes": list(scenes)}


def context_matches_scope(context: dict[str, Any], scope: dict[str, Any]) -> bool:
    scenes = scope.get("scenes") or []
    if scenes and context.get("scene") not in scenes:
        return False
    products = scope.get("product_keys") or []
    if products:
        product_key = context.get("product_key")
        if not product_key or product_key not in products:
            return False
    return True


def schema_catalog() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "scope_fields": [
            {"key": "product_keys", "label": "生效产品", "hint": "留空表示 App 下全部产品"},
            {"key": "scenes", "label": "生效场景", "hint": "留空表示不限场景（post/comment/ad 等）"},
        ],
        "model_slots": [
            {"key": k, "label": v["label"], "pipeline": v["pipeline"]}
            for k, v in {
                ModelEndpointSlot.CONTENT_PRE_REVIEW.value: {"label": "内容预审", "pipeline": "content"},
                ModelEndpointSlot.CONTENT_QC.value: {"label": "内容质检", "pipeline": "content"},
                ModelEndpointSlot.APPEAL_PRE_REVIEW.value: {"label": "申诉预审", "pipeline": "appeal"},
                ModelEndpointSlot.APPEAL_QC.value: {"label": "申诉质检", "pipeline": "appeal"},
            }.items()
        ],
        "model_modes": [
            {"key": "inherit", "label": "继承 App 模型配置"},
            {"key": "off", "label": "关闭"},
            {"key": "advisory", "label": "仅建议（送人审参考，不自动改判）"},
            {"key": "enforce", "label": "强制执行（可改变机审结果）"},
        ],
        "qc_modes": [
            {"key": "inherit", "label": "继承策略默认"},
            {"key": "off", "label": "不质检"},
            {"key": "model", "label": "模型质检"},
            {"key": "human", "label": "人工质检"},
            {"key": "model_advisory", "label": "模型建议（供人工参考）"},
        ],
        "disposition_actions": sorted(DISPOSITION_ACTIONS),
    }
