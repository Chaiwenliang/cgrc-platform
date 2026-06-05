"""Content governance model pre-review & QC — CAP-27."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from cgrc.core.enums import GovernanceDecision, ModelEndpointSlot
from cgrc.services.app_registry_store import (
    DatabaseAppRegistryStore,
    get_memory_app_registry,
    use_database_backend,
)
from cgrc.services.integration_spec import normalize_integration_config
from cgrc.services.llm_client import invoke_chat_completion
from cgrc.services.model_endpoint_config import resolve_slot_config
from cgrc.services.policy_engine import GovernanceHit

_PRE_SYSTEM = """你是内容安全预审模型。仅输出 JSON：
{"recommendation":"pass|review|block","confidence":0.0-1.0,"reason":"简短中文"}"""

_QC_SYSTEM = """你是内容安全质检模型，复核机审结果。仅输出 JSON：
{"recommendation":"pass|review|block","confidence":0.0-1.0,"reason":"简短中文"}"""


@dataclass
class ModelStepRecord:
    slot: str
    label: str
    mode: str
    recommendation: str
    confidence: float
    reason: str
    applied_decision: str | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "slot": self.slot,
            "label": self.label,
            "mode": self.mode,
            "recommendation": self.recommendation,
            "confidence": self.confidence,
            "reason": self.reason,
            "applied_decision": self.applied_decision,
        }


async def load_app_integration(app_id: str) -> dict[str, Any]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseAppRegistryStore(session)
            app = await store.get_by_key(app_id)
    else:
        app = await get_memory_app_registry().get_by_key(app_id)
    if not app:
        return normalize_integration_config(None)
    return normalize_integration_config(app.get("integration"))


def _recommendation_to_hit(
    recommendation: str,
    *,
    rule_prefix: str,
    confidence: float,
) -> GovernanceHit | None:
    rec = recommendation.lower().strip()
    if rec == "block":
        return GovernanceHit(
            GovernanceDecision.BLOCK,
            f"{rule_prefix}_block",
            True,
            "block",
            None,
            None,
            None,
        )
    if rec == "review":
        return GovernanceHit(
            GovernanceDecision.REVIEW,
            f"{rule_prefix}_review",
            False,
            "review",
            None,
            None,
            None,
        )
    if rec == "pass":
        return GovernanceHit(GovernanceDecision.PASS, None, False, None, None, None, None)
    if confidence >= 0.9 and rec == "reject":
        return GovernanceHit(GovernanceDecision.BLOCK, f"{rule_prefix}_reject", True, "block", None, None, None)
    return None


def _offline_pre_review(text: str) -> tuple[str, float, str]:
    lowered = text.lower()
    if "llm_pre_block" in lowered or "model_pre_block" in lowered:
        return "block", 0.97, "离线预审：命中 block 标记"
    if "llm_pre_review" in lowered or "model_pre_review" in lowered:
        return "review", 0.85, "离线预审：命中 review 标记"
    return "pass", 0.5, "离线预审：未命中风险标记"


def _offline_qc(text: str, policy_decision: str) -> tuple[str, float, str]:
    lowered = text.lower()
    if "llm_qc_block" in lowered or "model_qc_block" in lowered:
        return "block", 0.96, "离线质检：命中 block 标记"
    if "llm_qc_review" in lowered or "model_qc_review" in lowered:
        return "review", 0.8, "离线质检：命中 review 标记"
    if policy_decision == GovernanceDecision.PASS.value and "llm_qc_pass" in lowered:
        return "pass", 0.9, "离线质检：确认通过"
    return "pass", 0.4, "离线质检：维持策略结果"


def _effective_slot_enabled(resolved: dict[str, Any], slot_mode: str) -> bool:
    if slot_mode == "off":
        return False
    if slot_mode in ("advisory", "enforce"):
        return True
    return bool(resolved.get("enabled"))


async def run_content_pre_review(
    *,
    app_id: str,
    text: str,
    integration: dict[str, Any] | None = None,
    slot_mode: str = "inherit",
) -> tuple[GovernanceHit | None, ModelStepRecord | None]:
    integration = integration or await load_app_integration(app_id)
    resolved = resolve_slot_config(ModelEndpointSlot.CONTENT_PRE_REVIEW.value, integration=integration)
    if not _effective_slot_enabled(resolved, slot_mode):
        return None, None

    parsed, invoke_mode = await invoke_chat_completion(
        slot_key=ModelEndpointSlot.CONTENT_PRE_REVIEW.value,
        resolved=resolved,
        system_prompt=_PRE_SYSTEM,
        user_prompt=f"待审内容文本：\n{text[:4000]}",
    )
    if invoke_mode == "skipped" and slot_mode not in ("advisory", "enforce"):
        return None, None
    if invoke_mode == "llm" and parsed:
        rec = str(parsed.get("recommendation") or "pass")
        conf = float(parsed.get("confidence") or 0.5)
        reason = str(parsed.get("reason") or "模型返回")
        mode = "llm"
    else:
        rec, conf, reason = _offline_pre_review(text)
        mode = "offline" if invoke_mode != "llm" else "llm"

    hit = _recommendation_to_hit(rec, rule_prefix="model_pre", confidence=conf)
    record = ModelStepRecord(
        slot=ModelEndpointSlot.CONTENT_PRE_REVIEW.value,
        label="内容预审",
        mode=mode,
        recommendation=rec,
        confidence=conf,
        reason=reason,
        applied_decision=hit.decision.value if hit and hit.decision != GovernanceDecision.PASS and slot_mode == "enforce" else None,
    )
    if slot_mode == "advisory":
        return None, record
    return hit if hit and hit.decision != GovernanceDecision.PASS else None, record


async def run_content_qc(
    *,
    app_id: str,
    text: str,
    policy_hit: GovernanceHit,
    integration: dict[str, Any] | None = None,
    slot_mode: str = "inherit",
) -> tuple[GovernanceHit | None, ModelStepRecord | None]:
    integration = integration or await load_app_integration(app_id)
    resolved = resolve_slot_config(ModelEndpointSlot.CONTENT_QC.value, integration=integration)
    if not _effective_slot_enabled(resolved, slot_mode):
        return None, None

    parsed, invoke_mode = await invoke_chat_completion(
        slot_key=ModelEndpointSlot.CONTENT_QC.value,
        resolved=resolved,
        system_prompt=_QC_SYSTEM,
        user_prompt=(
            f"内容文本：\n{text[:4000]}\n\n"
            f"策略机审结果：{policy_hit.decision.value}，规则：{policy_hit.rule_id or '无'}"
        ),
    )
    if invoke_mode == "skipped":
        return None, None
    if invoke_mode == "llm" and parsed:
        rec = str(parsed.get("recommendation") or "pass")
        conf = float(parsed.get("confidence") or 0.5)
        reason = str(parsed.get("reason") or "模型返回")
        mode = "llm"
    else:
        rec, conf, reason = _offline_qc(text, policy_hit.decision.value)
        mode = "offline"

    hit = _recommendation_to_hit(rec, rule_prefix="model_qc", confidence=conf)
    enforce = slot_mode == "enforce"
    record = ModelStepRecord(
        slot=ModelEndpointSlot.CONTENT_QC.value,
        label="内容质检",
        mode=mode,
        recommendation=rec,
        confidence=conf,
        reason=reason,
        applied_decision=hit.decision.value if hit and hit.decision != GovernanceDecision.PASS and enforce else None,
    )
    if slot_mode == "human":
        return None, None
    if slot_mode in ("advisory", "model_advisory"):
        return None, record
    if hit is None or hit.decision == GovernanceDecision.PASS:
        return None, record
    return hit, record
