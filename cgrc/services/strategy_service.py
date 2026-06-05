"""Strategy CRUD and runtime activation — CAP-12."""

from __future__ import annotations

from typing import Any

from cgrc.core.enums import StrategyDomain, StrategyStatus
from cgrc.services.policy import Rule
from cgrc.services.policy_registry import set_bundle_rules
from cgrc.services.registration_registry import set_registration_rules
from cgrc.services.routing import RoutingConfig
from cgrc.services.routing_registry import set_routing_config
from cgrc.services.strategy_schema import normalize_strategy_config
from cgrc.services.strategy_store import StrategyStore
from cgrc.services.wordlist_service import sync_strategy_wordlists
from cgrc.services.policy import rule_from_dict


def _rules_from_config(config: dict[str, Any]) -> list[Rule]:
    normalized = normalize_strategy_config(config)
    return [rule_from_dict(item) for item in normalized.get("rules", [])]


def apply_strategy_to_runtime(strategy: dict[str, Any]) -> None:
    domain = strategy["domain"]
    config = strategy["config_json"]
    if domain == StrategyDomain.CONTENT.value:
        set_bundle_rules(strategy["bundle"], _rules_from_config(config))
    elif domain == StrategyDomain.ROUTING.value:
        set_routing_config(RoutingConfig(tag_to_bundle=dict(config.get("tag_to_bundle", {}))))
    elif domain == StrategyDomain.REGISTER.value:
        set_registration_rules(_rules_from_config(config))
    else:
        raise ValueError(f"unsupported strategy domain: {domain}")


async def activate_strategy(store: StrategyStore, strategy_id: str) -> dict[str, Any]:
    strategy = await store.get_by_id(strategy_id)
    if not strategy:
        raise KeyError("strategy not found")
    await store.deactivate_siblings(
        app_id=strategy["app_id"],
        domain=strategy["domain"],
        bundle=strategy["bundle"],
        except_id=strategy_id,
    )
    await sync_strategy_wordlists(strategy["app_id"], strategy["config_json"])
    apply_strategy_to_runtime(strategy)
    updated = await store.set_status(strategy_id, StrategyStatus.ACTIVE)
    if not updated:
        raise KeyError("strategy not found")
    return updated


async def deactivate_strategy(store: StrategyStore, strategy_id: str) -> dict[str, Any]:
    strategy = await store.get_by_id(strategy_id)
    if not strategy:
        raise KeyError("strategy not found")
    if strategy["status"] != StrategyStatus.ACTIVE.value:
        raise ValueError("strategy is not active")
    domain = strategy["domain"]
    if domain == StrategyDomain.CONTENT.value:
        set_bundle_rules(strategy["bundle"], None)
    elif domain == StrategyDomain.ROUTING.value:
        set_routing_config(None)
    elif domain == StrategyDomain.REGISTER.value:
        set_registration_rules(None)
    updated = await store.set_status(strategy_id, StrategyStatus.DRAFT)
    if not updated:
        raise KeyError("strategy not found")
    return updated
