"""Model endpoint slots — CAP-30 (config hub for CAP-27 LLM nodes)."""

from __future__ import annotations

from typing import Any

from cgrc.core.config import ModelSlotSettings, get_settings
from cgrc.core.enums import ModelEndpointSlot

SLOT_CATALOG: list[dict[str, str]] = [
    {
        "key": ModelEndpointSlot.CONTENT_PRE_REVIEW.value,
        "label": "内容预审",
        "description": "内容治理链路：策略/词库前的模型预判断",
        "pipeline": "content",
    },
    {
        "key": ModelEndpointSlot.CONTENT_QC.value,
        "label": "内容质检",
        "description": "内容治理链路：机审后的模型复核",
        "pipeline": "content",
    },
    {
        "key": ModelEndpointSlot.APPEAL_PRE_REVIEW.value,
        "label": "申诉预审",
        "description": "申诉提交后、送人审前的模型路由/驳回",
        "pipeline": "appeal",
    },
    {
        "key": ModelEndpointSlot.APPEAL_QC.value,
        "label": "申诉质检",
        "description": "申诉机审或人审后的模型复核（可选）",
        "pipeline": "appeal",
    },
    {
        "key": ModelEndpointSlot.ASSISTANT.value,
        "label": "治理助手",
        "description": "管理台右下角助手对话；未配置 LLM 时自动降级为离线汇总模式",
        "pipeline": "assistant",
    },
]

DEFAULT_APP_SLOT: dict[str, Any] = {
    "enabled": False,
    "use_platform_default": True,
    "base_url": "",
    "model": "",
    "timeout_seconds": None,
}


def _slot_settings(key: str) -> ModelSlotSettings:
    if key == ModelEndpointSlot.ASSISTANT.value:
        assistant = get_settings().assistant
        return ModelSlotSettings(
            enabled=assistant.enabled,
            base_url=assistant.base_url,
            api_key=assistant.api_key,
            model=assistant.model,
            timeout_seconds=assistant.timeout_seconds,
        )
    return getattr(get_settings().models, key)


def platform_assistant_public() -> dict[str, Any]:
    s = get_settings().assistant
    return {
        "enabled": s.enabled,
        "base_url": s.base_url,
        "model": s.model,
        "timeout_seconds": s.timeout_seconds,
        "api_key_configured": bool(s.api_key),
        "retention_days": s.retention_days,
    }


def normalize_app_slot(raw: dict[str, Any] | None) -> dict[str, Any]:
    out = dict(DEFAULT_APP_SLOT)
    if not raw:
        return out
    if "enabled" in raw:
        out["enabled"] = bool(raw["enabled"])
    if "use_platform_default" in raw:
        out["use_platform_default"] = bool(raw["use_platform_default"])
    if raw.get("base_url") is not None:
        out["base_url"] = str(raw["base_url"]).strip()
    if raw.get("model"):
        out["model"] = str(raw["model"]).strip()
    if raw.get("timeout_seconds") is not None:
        try:
            out["timeout_seconds"] = max(5, min(300, int(raw["timeout_seconds"])))
        except (TypeError, ValueError):
            out["timeout_seconds"] = None
    return out


def platform_slot_public(key: str) -> dict[str, Any]:
    if key == ModelEndpointSlot.ASSISTANT.value:
        return platform_assistant_public()
    s = _slot_settings(key)
    return {
        "enabled": s.enabled,
        "base_url": s.base_url,
        "model": s.model,
        "timeout_seconds": s.timeout_seconds,
        "api_key_configured": bool(s.api_key),
    }


def platform_defaults() -> dict[str, dict[str, Any]]:
    return {slot["key"]: platform_slot_public(slot["key"]) for slot in SLOT_CATALOG}


def normalize_model_endpoints(raw: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for slot in SLOT_CATALOG:
        key = slot["key"]
        per_app = raw.get(key) if isinstance(raw, dict) else None
        out[key] = normalize_app_slot(per_app if isinstance(per_app, dict) else None)
    return out


def model_endpoints_from_integration(integration: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    if not integration:
        return normalize_model_endpoints(None)
    raw = integration.get("model_endpoints")
    return normalize_model_endpoints(raw if isinstance(raw, dict) else None)


def resolve_slot_config(slot_key: str, *, integration: dict[str, Any] | None = None) -> dict[str, Any]:
    platform = platform_slot_public(slot_key)
    app_slots = model_endpoints_from_integration(integration)
    app_cfg = app_slots.get(slot_key) or normalize_app_slot(None)
    p = _slot_settings(slot_key)

    if app_cfg.get("use_platform_default", True):
        resolved = {
            "enabled": bool(platform["enabled"]) or bool(app_cfg.get("enabled")),
            "base_url": platform["base_url"],
            "model": platform["model"],
            "timeout_seconds": platform["timeout_seconds"],
            "source": "platform",
        }
    else:
        resolved = {
            "enabled": bool(app_cfg.get("enabled")),
            "base_url": app_cfg.get("base_url") or platform["base_url"],
            "model": app_cfg.get("model") or platform["model"],
            "timeout_seconds": app_cfg.get("timeout_seconds") or platform["timeout_seconds"],
            "source": "app",
        }

    resolved["api_key_configured"] = bool(p.api_key)
    resolved["slot"] = slot_key
    resolved["configured"] = bool(resolved["enabled"] and resolved["base_url"])
    return resolved


def resolve_all_for_app(integration: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    return {slot["key"]: resolve_slot_config(slot["key"], integration=integration) for slot in SLOT_CATALOG}
