"""Per-App appeal machine review settings — CAP-27."""

from __future__ import annotations

from typing import Any

DEFAULT_APPEAL_MACHINE_REVIEW: dict[str, Any] = {
    "enabled": True,
    "auto_reject_confidence": 0.95,
    "min_reason_length": 5,
    "reject_keywords": ["frivolous"],
    "short_reason_route": "reject",
}


def normalize_appeal_machine_config(raw: dict[str, Any] | None) -> dict[str, Any]:
    out = dict(DEFAULT_APPEAL_MACHINE_REVIEW)
    if not raw:
        return out
    if "enabled" in raw:
        out["enabled"] = bool(raw["enabled"])
    conf = raw.get("auto_reject_confidence")
    if conf is not None:
        try:
            out["auto_reject_confidence"] = max(0.0, min(1.0, float(conf)))
        except (TypeError, ValueError):
            pass
    min_len = raw.get("min_reason_length")
    if min_len is not None:
        try:
            out["min_reason_length"] = max(0, int(min_len))
        except (TypeError, ValueError):
            pass
    if isinstance(raw.get("reject_keywords"), list):
        out["reject_keywords"] = [str(k).strip() for k in raw["reject_keywords"] if str(k).strip()]
    route = raw.get("short_reason_route")
    if route in ("reject", "human"):
        out["short_reason_route"] = route
    return out


def appeal_machine_from_integration(integration: dict[str, Any] | None) -> dict[str, Any]:
    if not integration:
        return normalize_appeal_machine_config(None)
    raw = integration.get("appeal_machine_review")
    if not isinstance(raw, dict):
        return normalize_appeal_machine_config(None)
    return normalize_appeal_machine_config(raw)


async def load_appeal_machine_config(app_id: str) -> dict[str, Any]:
    from cgrc.services.app_registry_store import DatabaseAppRegistryStore, get_memory_app_registry, use_database_backend

    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseAppRegistryStore(session)
            app = await store.get_by_key(app_id)
    else:
        app = await get_memory_app_registry().get_by_key(app_id)
    if not app:
        return normalize_appeal_machine_config(None)
    integration = app.get("integration")
    if not isinstance(integration, dict):
        return normalize_appeal_machine_config(None)
    return appeal_machine_from_integration(integration)
