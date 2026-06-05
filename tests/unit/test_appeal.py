from cgrc.core.enums import AppealStatus, PenaltyStatus
from cgrc.services.appeal import on_appeal_decided, on_appeal_submitted, should_auto_route_to_human


class TestAppeal:
    def test_penalty_stays_during_appeal(self):
        assert on_appeal_submitted(PenaltyStatus.ACTIVE) == PenaltyStatus.APPEALING

    def test_appeal_approved_revokes(self):
        assert on_appeal_decided(AppealStatus.APPROVED, penalty_revoked=True) == PenaltyStatus.REVOKED

    def test_appeal_rejected_restores_active(self):
        assert on_appeal_decided(AppealStatus.REJECTED, penalty_revoked=False) == PenaltyStatus.ACTIVE

    def test_high_confidence_auto_reject(self):
        assert should_auto_route_to_human("reject", 0.96) == "auto_reject"

    def test_low_confidence_needs_human(self):
        assert should_auto_route_to_human("reject", 0.5) == "human_required"
