"""Registration check decision engine — CAP-08."""

from cgrc.core.enums import RegistrationDecision
from cgrc.services.policy import match_rules
from cgrc.services.registration_registry import REG_MEDIUM_RISK_TAG, get_registration_rules


def evaluate_registration(context: dict) -> tuple[RegistrationDecision, str | None, list[str]]:
    """Return (decision, hit_rule_id, tags_to_apply_on_notify)."""
    hit = match_rules(get_registration_rules(), context)
    if hit is None:
        return RegistrationDecision.ALLOW, None, []
    if hit.action == "block":
        return RegistrationDecision.BLOCK, hit.rule_id, []
    if hit.action == "challenge":
        return RegistrationDecision.CHALLENGE, hit.rule_id, [REG_MEDIUM_RISK_TAG]
    return RegistrationDecision.ALLOW, hit.rule_id, []
