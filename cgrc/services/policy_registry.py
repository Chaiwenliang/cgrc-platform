"""Policy rules registry — CAP-04/06 bundle support."""

from cgrc.services.policy import Rule

DEFAULT_BUNDLE = "default"
STRICT_BUNDLE = "strict"

DEFAULT_RULES: list[Rule] = [
    Rule(
        rule_id="R-block-spam",
        priority=10,
        conditions={"field": "content.text", "cmp": "contains", "value": "spam"},
        action="block_modifiable",
    ),
    Rule(
        rule_id="R-review-suspect",
        priority=20,
        conditions={"field": "content.text", "cmp": "contains", "value": "suspect"},
        action="review",
    ),
]

STRICT_RULES: list[Rule] = [
    Rule(
        rule_id="R-block-spam",
        priority=10,
        conditions={"field": "content.text", "cmp": "contains", "value": "spam"},
        action="block_modifiable",
    ),
    Rule(
        rule_id="R-review-suspect",
        priority=20,
        conditions={"field": "content.text", "cmp": "contains", "value": "suspect"},
        action="review",
    ),
    Rule(
        rule_id="R-strict-auto-review",
        priority=30,
        conditions={"field": "user.policy_bundle", "cmp": "eq", "value": STRICT_BUNDLE},
        action="review",
    ),
]

BUNDLE_RULES: dict[str, list[Rule]] = {
    DEFAULT_BUNDLE: DEFAULT_RULES,
    STRICT_BUNDLE: STRICT_RULES,
}

_active_rules: list[Rule] | None = None
_bundle_overrides: dict[str, list[Rule]] = {}


def get_rules_for_bundle(bundle: str) -> list[Rule]:
    if _active_rules is not None:
        return list(_active_rules)
    if bundle in _bundle_overrides:
        return list(_bundle_overrides[bundle])
    return list(BUNDLE_RULES.get(bundle, DEFAULT_RULES))


def get_active_rules() -> list[Rule]:
    return get_rules_for_bundle(DEFAULT_BUNDLE)


def set_active_rules(rules: list[Rule] | None) -> None:
    global _active_rules
    _active_rules = rules


def set_bundle_rules(bundle: str, rules: list[Rule] | None) -> None:
    if rules is None:
        _bundle_overrides.pop(bundle, None)
    else:
        _bundle_overrides[bundle] = rules


def reset_active_rules() -> None:
    global _active_rules
    _active_rules = None
    _bundle_overrides.clear()
