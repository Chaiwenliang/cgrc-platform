"""Resolve active strategy config at runtime — CAP-33."""

from __future__ import annotations

from typing import Any

from cgrc.core.enums import StrategyDomain, StrategyStatus
from cgrc.services.app_registry_store import (
    DatabaseAppRegistryStore,
    get_memory_app_registry,
    use_database_backend,
)
from cgrc.services.strategy_schema import (
    context_matches_scope,
    normalize_strategy_config,
    rule_effective_scope,
)
from cgrc.services.strategy_store import DatabaseStrategyStore, get_memory_strategy_store, use_database_backend as strategy_use_db


async def resolve_product_key(app_id: str, scene: str) -> str | None:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseAppRegistryStore(session)
            app = await store.get_by_key(app_id)
    else:
        app = await get_memory_app_registry().get_by_key(app_id)
    if not app:
        return None
    matches: list[str] = []
    for product in app.get("products") or []:
        scenes = product.get("scenes") or []
        if scene in scenes:
            matches.append(str(product.get("product_key") or ""))
    matches = [m for m in matches if m]
    if len(matches) == 1:
        return matches[0]
    return matches[0] if matches else None


async def get_active_content_strategy(app_id: str, bundle: str) -> dict[str, Any] | None:
    async def _load(store) -> dict[str, Any] | None:
        items = await store.list_strategies(app_id=app_id, domain=StrategyDomain.CONTENT.value, status=StrategyStatus.ACTIVE.value)
        for item in items:
            if item["bundle"] == bundle:
                cfg = normalize_strategy_config(item.get("config_json") or {})
                return {"id": item["id"], "name": item["name"], "bundle": item["bundle"], "config": cfg}
        return None

    if strategy_use_db():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            return await _load(DatabaseStrategyStore(session))
    return await _load(get_memory_strategy_store())


def slot_mode_from_strategy(
    strategy_config: dict[str, Any] | None,
    slot_key: str,
    *,
    rule_disposition: dict[str, Any] | None = None,
) -> str:
    if rule_disposition and rule_disposition.get("qc_mode") in ("off", "model", "human", "model_advisory"):
        qc = rule_disposition["qc_mode"]
        if slot_key.endswith("_qc"):
            if qc == "off":
                return "off"
            if qc == "human":
                return "human"
            if qc == "model_advisory":
                return "model_advisory"
            if qc == "model":
                return "enforce"
    if not strategy_config:
        return "inherit"
    pipe = strategy_config.get("model_pipeline") or {}
    slot_cfg = pipe.get(slot_key) if isinstance(pipe.get(slot_key), dict) else {}
    return str(slot_cfg.get("mode") or "inherit")


def should_attach_model_hints(strategy_config: dict[str, Any] | None, slot_key: str) -> bool:
    if not strategy_config:
        return True
    pipe = strategy_config.get("model_pipeline") or {}
    slot_cfg = pipe.get(slot_key) if isinstance(pipe.get(slot_key), dict) else {}
    return bool(slot_cfg.get("attach_to_human", True))


def resolve_appeal_queue_key(
    strategy_config: dict[str, Any] | None,
    *,
    appeal_type: str,
    scene: str,
    product_key: str | None,
    hit_rule_id: str | None = None,
) -> str | None:
    """Pick appeal_queue_key from active strategy rules (scope-aware)."""
    if not strategy_config:
        return None
    base_scope = strategy_config.get("scope") or {}
    context = {"scene": scene, "product_key": product_key, "appeal_type": appeal_type}
    rules = strategy_config.get("rules") or []
    if hit_rule_id:
        for rule in rules:
            if str(rule.get("rule_id")) == hit_rule_id:
                disp = rule.get("disposition") if isinstance(rule.get("disposition"), dict) else {}
                key = disp.get("appeal_queue_key")
                if key:
                    return str(key)
    for rule in sorted(rules, key=lambda r: int(r.get("priority") or 0)):
        scope = rule_effective_scope(rule, base_scope)
        if not context_matches_scope(context, scope):
            continue
        disp = rule.get("disposition") if isinstance(rule.get("disposition"), dict) else {}
        key = disp.get("appeal_queue_key")
        if key:
            return str(key)
    return None


def build_governance_resolution(
    *,
    active_strategy: dict[str, Any] | None,
    bundle: str,
    product_key: str | None,
    scene: str,
    strategy_scope: dict[str, Any],
    context: dict[str, Any],
    hit_rule_id: str | None,
    disposition_action: str | None,
    review_queue_key: str | None = None,
) -> dict[str, Any]:
    scope_active = bool(strategy_scope.get("product_keys") or strategy_scope.get("scenes"))
    scope_matched = context_matches_scope(context, strategy_scope)
    return {
        "strategy_id": active_strategy["id"] if active_strategy else None,
        "strategy_name": active_strategy.get("name") if active_strategy else None,
        "bundle": bundle,
        "product_key": product_key,
        "scene": scene,
        "scope_active": scope_active,
        "scope_matched": scope_matched,
        "scope_mismatch_reason": None
        if scope_matched or not scope_active
        else _scope_mismatch_reason(strategy_scope, context),
        "hit_rule_id": hit_rule_id,
        "disposition_action": disposition_action,
        "review_queue_key": review_queue_key,
    }


def _scope_mismatch_reason(scope: dict[str, Any], context: dict[str, Any]) -> str:
    scenes = scope.get("scenes") or []
    if scenes and context.get("scene") not in scenes:
        return f"scene_not_in_scope:{context.get('scene')}"
    products = scope.get("product_keys") or []
    if products:
        pk = context.get("product_key")
        if not pk:
            return "product_key_unknown"
        if pk not in products:
            return f"product_not_in_scope:{pk}"
    return "scope_mismatch"
