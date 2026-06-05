"""Registration risk rules — CAP-08."""

from cgrc.services.policy import Rule

REG_MEDIUM_RISK_TAG = "reg_medium_risk"

DEFAULT_REGISTRATION_RULES: list[Rule] = [
    Rule(
        rule_id="R-reg-block-ip",
        priority=10,
        conditions={"field": "register.ip_blocked", "cmp": "eq", "value": True},
        action="block",
    ),
    Rule(
        rule_id="R-reg-block-phone",
        priority=10,
        conditions={"field": "register.phone_blocked", "cmp": "eq", "value": True},
        action="block",
    ),
    Rule(
        rule_id="R-reg-block-device",
        priority=10,
        conditions={"field": "register.device_blocked", "cmp": "eq", "value": True},
        action="block",
    ),
    Rule(
        rule_id="R-reg-block-ip-rate",
        priority=20,
        conditions={"field": "register.ip_registration_count", "cmp": "gte", "value": 5},
        action="block",
    ),
    Rule(
        rule_id="R-reg-challenge-ip-rate",
        priority=30,
        conditions={"field": "register.ip_registration_count", "cmp": "gte", "value": 3},
        action="challenge",
    ),
]

_active_rules: list[Rule] | None = None


def get_registration_rules() -> list[Rule]:
    if _active_rules is not None:
        return list(_active_rules)
    return list(DEFAULT_REGISTRATION_RULES)


def set_registration_rules(rules: list[Rule] | None) -> None:
    global _active_rules
    _active_rules = rules


def reset_registration_rules() -> None:
    set_registration_rules(None)
