from cgrc.services.policy import Rule, match_rules
from cgrc.services.routing import DEFAULT_BUNDLE, RoutingConfig, is_special_path


class TestPolicyEngine:
    def test_keyword_hit(self):
        rules = [
            Rule(
                "R1",
                10,
                {"field": "content.text", "cmp": "contains", "value": "spam"},
                "block",
            )
        ]
        hit = match_rules(rules, {"content": {"text": "this is spam content"}})
        assert hit is not None
        assert hit.rule_id == "R1"

    def test_priority_lower_wins(self):
        rules = [
            Rule("R-low", 5, {"field": "content.text", "cmp": "contains", "value": "x"}, "review"),
            Rule("R-high", 10, {"field": "content.text", "cmp": "contains", "value": "x"}, "block"),
        ]
        hit = match_rules(rules, {"content": {"text": "x"}})
        assert hit.rule_id == "R-low"

    def test_violation_count_gte(self):
        rules = [
            Rule(
                "R-count",
                1,
                {"field": "user.violation_count_7d", "cmp": "gte", "value": 3},
                "apply_penalty",
            )
        ]
        hit = match_rules(rules, {"user": {"violation_count_7d": 3}})
        assert hit is not None


class TestRouting:
    def test_new_user_default_bundle(self):
        cfg = RoutingConfig(tag_to_bundle={"high_risk": "strict"})
        assert cfg.resolve_bundle([]) == DEFAULT_BUNDLE
        assert not is_special_path(cfg.resolve_bundle([]))

    def test_tagged_user_special_bundle(self):
        cfg = RoutingConfig(tag_to_bundle={"high_risk": "strict"})
        assert is_special_path(cfg.resolve_bundle(["high_risk"]))
