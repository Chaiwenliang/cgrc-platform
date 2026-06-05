from dataclasses import dataclass
from datetime import datetime, timezone

from cgrc.core.enums import PENALTY_PRIORITY, PenaltyAction, PenaltyStatus, Scene


@dataclass(frozen=True)
class Penalty:
    action: PenaltyAction
    status: PenaltyStatus
    scene_scope: str | None = None
    expires_at: datetime | None = None


def _is_restricting(p: Penalty, now: datetime) -> bool:
    if p.status not in (PenaltyStatus.ACTIVE, PenaltyStatus.APPEALING):
        return False
    if p.expires_at and p.expires_at <= now:
        return False
    return True


def _is_active(p: Penalty, now: datetime) -> bool:
    return _is_restricting(p, now) and p.status == PenaltyStatus.ACTIVE


def active_penalties(penalties: list[Penalty], now: datetime | None = None) -> list[Penalty]:
    now = now or datetime.now(timezone.utc)
    return [p for p in penalties if _is_active(p, now)]


def restricting_penalties(penalties: list[Penalty], now: datetime | None = None) -> list[Penalty]:
    now = now or datetime.now(timezone.utc)
    return [p for p in penalties if _is_restricting(p, now)]


def dominant_penalty(penalties: list[Penalty], now: datetime | None = None) -> Penalty | None:
    restricting = restricting_penalties(penalties, now)
    if not restricting:
        return None
    return min(restricting, key=lambda p: PENALTY_PRIORITY.get(p.action, 99))


def can_submit_content(
    penalties: list[Penalty],
    scene: Scene,
    now: datetime | None = None,
) -> tuple[bool, str | None]:
    now = now or datetime.now(timezone.utc)
    for p in restricting_penalties(penalties, now):
        if p.action == PenaltyAction.LOGIN_BAN:
            return False, "login_ban"
        if p.action == PenaltyAction.POST_BAN and scene in (Scene.POST, Scene.COMMENT):
            return False, "post_ban"
        if p.action == PenaltyAction.AD_BAN and scene == Scene.AD:
            return False, "ad_ban"
        if p.action == PenaltyAction.MUTE and scene == Scene.COMMENT:
            return False, "mute"
    return True, None


def restrictions_payload(penalties: list[Penalty], now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    restricting = restricting_penalties(penalties, now)
    active = active_penalties(penalties, now)
    dom = dominant_penalty(penalties, now)
    return {
        "actions": [p.action.value for p in restricting],
        "dominant": dom.action.value if dom else None,
        "can_post": can_submit_content(penalties, Scene.POST, now)[0],
        "can_comment": can_submit_content(penalties, Scene.COMMENT, now)[0],
        "can_ad": can_submit_content(penalties, Scene.AD, now)[0],
        "appealing": any(p.status == PenaltyStatus.APPEALING for p in restricting),
    }
