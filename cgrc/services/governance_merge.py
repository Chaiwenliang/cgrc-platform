"""Merge policy + model governance hits — CAP-27."""

from __future__ import annotations

from cgrc.core.enums import GovernanceDecision
from cgrc.services.policy_engine import GovernanceHit

_SEVERITY: dict[GovernanceDecision, int] = {
    GovernanceDecision.BLOCK: 50,
    GovernanceDecision.REVIEW: 40,
    GovernanceDecision.AUTHOR_ONLY: 35,
    GovernanceDecision.DEMOTE: 30,
    GovernanceDecision.FOLD: 25,
    GovernanceDecision.PASS: 10,
}


def merge_governance_hits(*hits: GovernanceHit | None) -> GovernanceHit:
    best: GovernanceHit | None = None
    best_score = -1
    for hit in hits:
        if hit is None:
            continue
        score = _SEVERITY.get(hit.decision, 0)
        if score > best_score:
            best = hit
            best_score = score
    if best is None:
        return GovernanceHit(GovernanceDecision.PASS, None, False, None, None, None, None)
    return best


def model_may_escalate_only(current: GovernanceHit, model_hit: GovernanceHit | None) -> GovernanceHit:
    """QC may only escalate severity, not relax policy outcome."""
    if model_hit is None:
        return current
    if _SEVERITY.get(model_hit.decision, 0) > _SEVERITY.get(current.decision, 0):
        return model_hit
    return current
