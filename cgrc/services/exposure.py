from cgrc.core.enums import DEFAULT_EXPOSURE_WEIGHT, ExposureTier, GovernanceDecision


def tier_for_decision(decision: GovernanceDecision) -> ExposureTier:
    if decision == GovernanceDecision.PASS:
        return ExposureTier.L1_COLD
    return ExposureTier.L0_ZERO


def weight_for_tier(tier: ExposureTier) -> float:
    return DEFAULT_EXPOSURE_WEIGHT[tier]


def boost_tier(current: ExposureTier, *, likes: int, threshold: int = 10) -> ExposureTier:
    if current == ExposureTier.L0_ZERO:
        return current
    if likes >= threshold and current == ExposureTier.L1_COLD:
        return ExposureTier.L2_NORMAL
    return current


def demote_on_negative_signal(current: ExposureTier) -> ExposureTier:
    if current in (ExposureTier.L1_COLD, ExposureTier.L2_NORMAL):
        return ExposureTier.L_NEG_DEMOTE
    return current
