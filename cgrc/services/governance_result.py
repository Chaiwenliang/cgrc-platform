from cgrc.core.enums import (
    AuthorVisibility,
    ExposureTier,
    GovernanceDecision,
    PublicVisibility,
)


def apply_governance_decision(
    decision: GovernanceDecision,
    *,
    modifiable: bool = False,
) -> tuple[PublicVisibility, AuthorVisibility, ExposureTier]:
    if decision == GovernanceDecision.PASS:
        return PublicVisibility.VISIBLE, AuthorVisibility.VISIBLE, ExposureTier.L1_COLD
    if decision == GovernanceDecision.REVIEW:
        return PublicVisibility.HIDDEN, AuthorVisibility.VISIBLE, ExposureTier.L0_ZERO
    if decision == GovernanceDecision.DEMOTE:
        return PublicVisibility.DEMOTED, AuthorVisibility.VISIBLE, ExposureTier.L_NEG_DEMOTE
    if decision == GovernanceDecision.FOLD:
        return PublicVisibility.FOLDED, AuthorVisibility.VISIBLE, ExposureTier.L1_COLD
    if decision == GovernanceDecision.AUTHOR_ONLY:
        return PublicVisibility.HIDDEN, AuthorVisibility.VISIBLE, ExposureTier.L0_ZERO
    if decision == GovernanceDecision.BLOCK:
        if modifiable:
            return (
                PublicVisibility.HIDDEN,
                AuthorVisibility.VISIBLE_WITH_PROMPT,
                ExposureTier.L0_ZERO,
            )
        return PublicVisibility.HIDDEN, AuthorVisibility.VISIBLE, ExposureTier.L0_ZERO
    return PublicVisibility.VISIBLE, AuthorVisibility.VISIBLE, ExposureTier.L1_COLD


def apply_human_review(
    approved: bool,
    *,
    modifiable: bool = False,
) -> tuple[PublicVisibility, AuthorVisibility, ExposureTier]:
    decision = GovernanceDecision.PASS if approved else GovernanceDecision.BLOCK
    return apply_governance_decision(decision, modifiable=modifiable)
