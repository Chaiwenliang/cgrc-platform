"""Exposure recalculation from engagement metrics — CAP-07."""

from cgrc.core.enums import ExposureTier, GovernanceDecision
from cgrc.services.exposure import boost_tier, demote_on_negative_signal, tier_for_decision, weight_for_tier


def initial_exposure_for_decision(decision: str, tier: ExposureTier | None = None) -> tuple[str, float]:
    if decision == GovernanceDecision.DEMOTE.value:
        t = ExposureTier.L_NEG_DEMOTE
        return t.value, weight_for_tier(t)
    if decision == GovernanceDecision.FOLD.value:
        t = tier or ExposureTier.L1_COLD
        return t.value, weight_for_tier(t)
    if decision not in (GovernanceDecision.PASS.value,):
        t = ExposureTier.L0_ZERO
        return t.value, weight_for_tier(t)
    t = tier or ExposureTier.L1_COLD
    return t.value, weight_for_tier(t)


def recalculate_exposure(
    *,
    current_tier: str | None,
    governance_decision: str | None,
    metrics: dict,
    likes_threshold: int = 10,
    reports_threshold: int = 3,
) -> tuple[str, float, str | None]:
    """Return (tier, weight, demote_reason)."""
    if governance_decision != GovernanceDecision.PASS.value:
        t = ExposureTier.L0_ZERO
        return t.value, weight_for_tier(t), None

    tier = ExposureTier(current_tier) if current_tier else ExposureTier.L1_COLD
    likes = int(metrics.get("likes", 0))
    reports = int(metrics.get("reports", 0))

    if reports >= reports_threshold:
        tier = demote_on_negative_signal(tier)
        return tier.value, weight_for_tier(tier), "high_reports"

    tier = boost_tier(tier, likes=likes, threshold=likes_threshold)
    return tier.value, weight_for_tier(tier), None
