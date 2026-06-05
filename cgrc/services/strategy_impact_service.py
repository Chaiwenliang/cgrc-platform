"""Strategy hit impact aggregation — CAP-24."""

from __future__ import annotations

from collections import Counter
from typing import Any

from cgrc.services.content_store import DatabaseContentStore, get_memory_store, use_database_backend
from cgrc.services.strategy_config_builder import rule_ids_from_config
from cgrc.services.strategy_store import DatabaseStrategyStore, get_memory_strategy_store


def _strategy_config(strategy: dict[str, Any]) -> dict[str, Any]:
    config = strategy.get("config_json")
    return config if isinstance(config, dict) else {}


def _impact_from_items(
    strategy: dict[str, Any],
    content_items: list[dict[str, Any]],
) -> dict[str, Any]:
    config = _strategy_config(strategy)
    rule_ids = set(rule_ids_from_config(config))
    bundle = strategy.get("bundle")
    hits = [
        i
        for i in content_items
        if i.get("hit_rule_id") in rule_ids
        and (bundle is None or i.get("policy_bundle") == bundle)
    ]
    by_decision = dict(Counter(str(i.get("governance_decision") or "unknown") for i in hits))
    by_visibility = dict(Counter(str(i.get("public_visibility") or "unknown") for i in hits))
    by_rule = dict(Counter(str(i.get("hit_rule_id") or "unknown") for i in hits))
    return {
        "strategy_id": strategy["id"],
        "name": strategy.get("name"),
        "bundle": bundle,
        "status": strategy.get("status"),
        "version": strategy.get("version"),
        "rule_ids": sorted(rule_ids),
        "hit_count": len(hits),
        "by_decision": by_decision,
        "by_visibility": by_visibility,
        "by_rule": by_rule,
        "drilldown": f"/content?hit_rule_id={','.join(sorted(rule_ids))}" if rule_ids else "/content",
    }


async def _load_content_items(app_id: str) -> list[dict[str, Any]]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseContentStore(session)
            return await store.list_by_app(app_id)
    return await get_memory_store().list_by_app(app_id)


async def _load_strategies(app_id: str) -> list[dict[str, Any]]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseStrategyStore(session)
            return await store.list_strategies(app_id=app_id)
    return await get_memory_strategy_store().list_strategies(app_id=app_id)


async def list_strategy_impacts(app_id: str) -> dict[str, Any]:
    strategies = await _load_strategies(app_id)
    content_items = await _load_content_items(app_id)
    content_strategies = [s for s in strategies if s.get("domain") == "content"]
    items = [_impact_from_items(s, content_items) for s in content_strategies]
    items.sort(key=lambda x: x["hit_count"], reverse=True)
    return {
        "app_id": app_id,
        "total_strategies": len(content_strategies),
        "total_hits": sum(i["hit_count"] for i in items),
        "items": items,
    }


async def get_strategy_impact(app_id: str, strategy_id: str) -> dict[str, Any]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseStrategyStore(session)
            strategy = await store.get_by_id(strategy_id)
    else:
        strategy = await get_memory_strategy_store().get_by_id(strategy_id)
    if not strategy or strategy.get("app_id") != app_id:
        raise KeyError("strategy not found")
    content_items = await _load_content_items(app_id)
    body = _impact_from_items(strategy, content_items)
    body["app_id"] = app_id
    return body
