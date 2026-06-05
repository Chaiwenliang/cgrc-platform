from cgrc.core.enums import AppealStatus, PenaltyStatus
from cgrc.services.appeal_machine_config import normalize_appeal_machine_config


def on_appeal_submitted(penalty_status: PenaltyStatus) -> PenaltyStatus:
    if penalty_status == PenaltyStatus.ACTIVE:
        return PenaltyStatus.APPEALING
    return penalty_status


def on_appeal_decided(appeal_status: AppealStatus, *, penalty_revoked: bool) -> PenaltyStatus | None:
    if appeal_status == AppealStatus.APPROVED and penalty_revoked:
        return PenaltyStatus.REVOKED
    if appeal_status == AppealStatus.REJECTED:
        return PenaltyStatus.ACTIVE
    return None


def run_machine_review(*, reason: str, machine_config: dict | None = None) -> tuple[str, float]:
    """Return (recommendation, confidence). Uses per-App config when provided."""
    cfg = normalize_appeal_machine_config(machine_config)
    if not cfg["enabled"]:
        return "review", 0.0

    text = reason.strip()
    min_len = int(cfg["min_reason_length"])
    if len(text) < min_len:
        if cfg.get("short_reason_route") == "human":
            return "review", 0.35
        return "reject", 0.98

    keywords = cfg.get("reject_keywords") or []
    lowered = text.lower()
    for kw in keywords:
        if lowered == str(kw).strip().lower():
            return "reject", 0.96

    return "reject", 0.4


def should_auto_route_to_human(
    recommendation: str,
    confidence: float,
    *,
    machine_config: dict | None = None,
) -> str:
    cfg = normalize_appeal_machine_config(machine_config)
    if not cfg["enabled"]:
        return "human_required"
    threshold = float(cfg["auto_reject_confidence"])
    if recommendation == "reject" and confidence >= threshold:
        return "auto_reject"
    return "human_required"
