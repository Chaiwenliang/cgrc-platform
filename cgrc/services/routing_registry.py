"""Tag → policy bundle routing — CAP-06."""

from cgrc.services.routing import DEFAULT_BUNDLE, RoutingConfig, is_special_path

# CAP-12 将迁入策略配置台；当前内置映射
DEFAULT_ROUTING = RoutingConfig(
    tag_to_bundle={
        "high_risk": "strict",
        "manual_watch": "strict",
    }
)

_active_routing: RoutingConfig | None = None


def get_routing_config() -> RoutingConfig:
    return _active_routing or DEFAULT_ROUTING


def set_routing_config(config: RoutingConfig | None) -> None:
    global _active_routing
    _active_routing = config


def resolve_policy_bundle(tags: list[str]) -> str:
    return get_routing_config().resolve_bundle(tags)


def reset_routing_config() -> None:
    set_routing_config(None)


__all__ = [
    "DEFAULT_BUNDLE",
    "is_special_path",
    "resolve_policy_bundle",
    "reset_routing_config",
    "set_routing_config",
]
