from datetime import datetime, timedelta, timezone

from cgrc.core.enums import (
    AuthorVisibility,
    ExposureTier,
    GovernanceDecision,
    PenaltyAction,
    PenaltyStatus,
    PublicVisibility,
    Scene,
)
from cgrc.services.exposure import boost_tier, demote_on_negative_signal, weight_for_tier
from cgrc.services.governance_result import apply_governance_decision, apply_human_review
from cgrc.services.penalty import Penalty, active_penalties, can_submit_content, dominant_penalty
from cgrc.services.visibility import initial_visibility


class TestInitialVisibility:
    def test_post_under_review(self):
        pub, auth = initial_visibility(Scene.POST)
        assert pub == PublicVisibility.UNDER_REVIEW
        assert auth == AuthorVisibility.VISIBLE

    def test_comment_self_visible(self):
        pub, auth = initial_visibility(Scene.COMMENT)
        assert pub == PublicVisibility.HIDDEN
        assert auth == AuthorVisibility.VISIBLE


class TestGovernanceDecision:
    def test_pass(self):
        pub, auth, tier = apply_governance_decision(GovernanceDecision.PASS)
        assert pub == PublicVisibility.VISIBLE
        assert tier == ExposureTier.L1_COLD

    def test_block_modifiable(self):
        pub, auth, _ = apply_governance_decision(GovernanceDecision.BLOCK, modifiable=True)
        assert auth == AuthorVisibility.VISIBLE_WITH_PROMPT

    def test_human_approve(self):
        pub, _, tier = apply_human_review(True)
        assert pub == PublicVisibility.VISIBLE
        assert tier == ExposureTier.L1_COLD


class TestExposure:
    def test_boost_on_likes(self):
        assert boost_tier(ExposureTier.L1_COLD, likes=10) == ExposureTier.L2_NORMAL

    def test_demote(self):
        assert demote_on_negative_signal(ExposureTier.L2_NORMAL) == ExposureTier.L_NEG_DEMOTE

    def test_weight_ordering(self):
        assert weight_for_tier(ExposureTier.L2_NORMAL) > weight_for_tier(ExposureTier.L1_COLD)


class TestPenalty:
    def test_login_ban_blocks_all(self):
        p = Penalty(PenaltyAction.LOGIN_BAN, PenaltyStatus.ACTIVE)
        for scene in (Scene.POST, Scene.COMMENT, Scene.AD):
            ok, reason = can_submit_content([p], scene)
            assert not ok
            assert reason == "login_ban"

    def test_expired_penalty_not_active(self):
        past = datetime.now(timezone.utc) - timedelta(hours=1)
        p = Penalty(PenaltyAction.POST_BAN, PenaltyStatus.ACTIVE, expires_at=past)
        assert active_penalties([p]) == []

    def test_dominant_login_over_mute(self):
        mute = Penalty(PenaltyAction.MUTE, PenaltyStatus.ACTIVE)
        login = Penalty(PenaltyAction.LOGIN_BAN, PenaltyStatus.ACTIVE)
        assert dominant_penalty([mute, login]).action == PenaltyAction.LOGIN_BAN
