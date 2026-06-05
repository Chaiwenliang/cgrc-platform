"""Map rule actions to governance decisions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from cgrc.core.enums import GovernanceDecision
from cgrc.services.policy import Rule, explain_rule_hit, match_rules
from cgrc.services.policy_registry import get_rules_for_bundle

CONTENT_RULE_ACTIONS = frozenset(
    {
        "pass",
        "block",
        "block_modifiable",
        "review",
        "demote",
        "fold",
        "author_only",
    }
)


@dataclass
class GovernanceHit:
    decision: GovernanceDecision
    rule_id: str | None
    modifiable: bool
    action: str | None
    notify: dict[str, Any] | None
    disposition: dict[str, Any] | None = None
    hit_detail: dict[str, Any] | None = None


def _decision_for_action(action: str) -> tuple[GovernanceDecision, bool]:
    modifiable = action == "block_modifiable"
    if action in ("block", "block_modifiable"):
        return GovernanceDecision.BLOCK, modifiable
    if action == "review":
        return GovernanceDecision.REVIEW, modifiable
    if action == "demote":
        return GovernanceDecision.DEMOTE, modifiable
    if action == "fold":
        return GovernanceDecision.FOLD, modifiable
    if action == "author_only":
        return GovernanceDecision.AUTHOR_ONLY, modifiable
    if action == "pass":
        return GovernanceDecision.PASS, modifiable
    return GovernanceDecision.PASS, modifiable


def evaluate_content(
    context: dict,
    *,
    bundle: str = "default",
    strategy_scope: dict[str, Any] | None = None,
) -> GovernanceHit:
    hit = match_rules(get_rules_for_bundle(bundle), context, strategy_scope=strategy_scope)
    if hit is None:
        return GovernanceHit(GovernanceDecision.PASS, None, False, None, None, None, None)
    decision, modifiable = _decision_for_action(hit.action)
    hit_detail = explain_rule_hit(hit, context, decision=decision.value)
    return GovernanceHit(
        decision=decision,
        rule_id=hit.rule_id,
        modifiable=modifiable,
        action=hit.action,
        notify=hit.notify,
        disposition=hit.disposition,
        hit_detail=hit_detail,
    )


def evaluate_content_legacy(context: dict, *, bundle: str = "default") -> tuple[GovernanceDecision, str | None, bool]:
    """Backward-compatible tuple return for callers not yet migrated."""
    result = evaluate_content(context, bundle=bundle)
    return result.decision, result.rule_id, result.modifiable
