"""Appeal model pre-review & QC — CAP-27/33."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from cgrc.core.enums import ModelEndpointSlot
from cgrc.services.content_model_service import ModelStepRecord, load_app_integration
from cgrc.services.integration_spec import normalize_integration_config
from cgrc.services.llm_client import invoke_chat_completion
from cgrc.services.model_endpoint_config import resolve_slot_config

_APPEAL_PRE_SYSTEM = """你是申诉预审模型。仅输出 JSON：
{"recommendation":"pass|review|reject","confidence":0.0-1.0,"reason":"简短中文"}"""

_APPEAL_QC_SYSTEM = """你是申诉质检模型，复核机审与申诉理由。仅输出 JSON：
{"recommendation":"pass|review|reject","confidence":0.0-1.0,"reason":"简短中文"}"""


def _effective_slot_enabled(resolved: dict[str, Any], slot_mode: str) -> bool:
    if slot_mode == "off":
        return False
    if slot_mode in ("advisory", "enforce"):
        return True
    return bool(resolved.get("enabled"))


def _offline_appeal_pre_review(reason: str) -> tuple[str, float, str]:
    lowered = reason.lower()
    if "appeal_pre_reject" in lowered or "model_appeal_reject" in lowered:
        return "reject", 0.96, "离线申诉预审：命中 reject 标记"
    if "appeal_pre_review" in lowered:
        return "review", 0.82, "离线申诉预审：建议人工复核"
    return "pass", 0.45, "离线申诉预审：理由未命中风险标记"


def _offline_appeal_qc(reason: str, pre_rec: str) -> tuple[str, float, str]:
    lowered = reason.lower()
    if "appeal_qc_reject" in lowered:
        return "reject", 0.94, "离线申诉质检：建议驳回"
    if pre_rec == "reject":
        return "reject", 0.7, "离线申诉质检：维持预审驳回"
    return "pass", 0.5, "离线申诉质检：维持待人审"


async def run_appeal_pre_review(
    *,
    app_id: str,
    reason: str,
    integration: dict[str, Any] | None = None,
    slot_mode: str = "inherit",
    appeal_type: str = "",
    target_id: str = "",
) -> tuple[str, float, str, ModelStepRecord | None]:
    """Return (recommendation, confidence, route_hint, record). route_hint: auto_reject|human_required."""
    integration = integration or await load_app_integration(app_id)
    resolved = resolve_slot_config(ModelEndpointSlot.APPEAL_PRE_REVIEW.value, integration=integration)
    if not _effective_slot_enabled(resolved, slot_mode):
        return "review", 0.0, "human_required", None

    user_prompt = (
        f"申诉类型：{appeal_type}\n目标 ID：{target_id}\n申诉理由：\n{reason[:4000]}"
    )
    parsed, invoke_mode = await invoke_chat_completion(
        slot_key=ModelEndpointSlot.APPEAL_PRE_REVIEW.value,
        resolved=resolved,
        system_prompt=_APPEAL_PRE_SYSTEM,
        user_prompt=user_prompt,
    )
    if invoke_mode == "skipped" and slot_mode not in ("advisory", "enforce"):
        return "review", 0.0, "human_required", None
    if invoke_mode == "llm" and parsed:
        rec = str(parsed.get("recommendation") or "pass")
        conf = float(parsed.get("confidence") or 0.5)
        reason_text = str(parsed.get("reason") or "模型返回")
        mode = "llm"
    else:
        rec, conf, reason_text = _offline_appeal_pre_review(reason)
        mode = "offline" if invoke_mode != "llm" else "llm"

    record = ModelStepRecord(
        slot=ModelEndpointSlot.APPEAL_PRE_REVIEW.value,
        label="申诉预审",
        mode=mode,
        recommendation=rec,
        confidence=conf,
        reason=reason_text,
        applied_decision=rec if slot_mode == "enforce" and rec == "reject" else None,
    )
    route = _route_from_recommendation(rec, conf, enforce=slot_mode == "enforce")
    if slot_mode == "advisory":
        return rec, conf, "human_required", record
    return rec, conf, route, record


async def run_appeal_qc(
    *,
    app_id: str,
    reason: str,
    pre_recommendation: str,
    integration: dict[str, Any] | None = None,
    slot_mode: str = "inherit",
) -> ModelStepRecord | None:
    integration = integration or normalize_integration_config(integration)
    resolved = resolve_slot_config(ModelEndpointSlot.APPEAL_QC.value, integration=integration)
    if not _effective_slot_enabled(resolved, slot_mode):
        return None
    if slot_mode == "human":
        return None

    parsed, invoke_mode = await invoke_chat_completion(
        slot_key=ModelEndpointSlot.APPEAL_QC.value,
        resolved=resolved,
        system_prompt=_APPEAL_QC_SYSTEM,
        user_prompt=f"申诉理由：\n{reason[:4000]}\n预审建议：{pre_recommendation}",
    )
    if invoke_mode == "skipped" and slot_mode not in ("advisory", "model_advisory", "enforce"):
        return None
    if invoke_mode == "llm" and parsed:
        rec = str(parsed.get("recommendation") or "pass")
        conf = float(parsed.get("confidence") or 0.5)
        reason_text = str(parsed.get("reason") or "模型返回")
        mode = "llm"
    else:
        rec, conf, reason_text = _offline_appeal_qc(reason, pre_recommendation)
        mode = "offline"

    return ModelStepRecord(
        slot=ModelEndpointSlot.APPEAL_QC.value,
        label="申诉质检",
        mode=mode,
        recommendation=rec,
        confidence=conf,
        reason=reason_text,
        applied_decision=rec if slot_mode == "enforce" and rec == "reject" else None,
    )


def _route_from_recommendation(recommendation: str, confidence: float, *, enforce: bool) -> str:
    rec = recommendation.lower().strip()
    if enforce and rec == "reject" and confidence >= 0.85:
        return "auto_reject"
    return "human_required"
