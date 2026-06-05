"""Author assessment payload for human review — tags, profile, penalties, risk hints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from cgrc.core.enums import PenaltyAction, PenaltyStatus
from cgrc.services.penalty import Penalty, active_penalties, restrictions_payload
from cgrc.services.penalty_store import PenaltyStore
from cgrc.services.tag_store import TagStore


def _record_to_penalty(record: dict[str, Any]) -> Penalty:
    expires = record.get("expires_at")
    if isinstance(expires, str):
        expires = datetime.fromisoformat(expires)
    return Penalty(
        action=PenaltyAction(record["action"]),
        status=PenaltyStatus(record["status"]),
        expires_at=expires,
    )


def _payload_dict(item: dict[str, Any]) -> dict[str, Any]:
    raw = item.get("payload")
    return raw if isinstance(raw, dict) else {}


def _metadata_dict(item: dict[str, Any]) -> dict[str, Any]:
    meta = _payload_dict(item).get("metadata")
    return meta if isinstance(meta, dict) else {}


def _user_profile_from_item(item: dict[str, Any]) -> dict[str, Any]:
    profile = _metadata_dict(item).get("user_profile")
    return dict(profile) if isinstance(profile, dict) else {}


def _content_metrics(item: dict[str, Any]) -> dict[str, Any]:
    metrics = item.get("metrics")
    return dict(metrics) if isinstance(metrics, dict) else {}


def _penalty_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for row in records:
        expires = row.get("expires_at")
        if hasattr(expires, "isoformat"):
            expires = expires.isoformat()
        out.append(
            {
                "id": row.get("id"),
                "action": row.get("action"),
                "status": row.get("status"),
                "reason_code": row.get("reason_code"),
                "source": row.get("source"),
                "expires_at": expires,
            }
        )
    return out


def _build_risk_hints(
    *,
    tags: list[str],
    profile: dict[str, Any],
    restrictions: dict[str, Any],
    active_penalty_count: int,
    historical_penalty_count: int,
) -> list[str]:
    hints: list[str] = []
    tag_set = set(tags)
    if "high_risk" in tag_set:
        hints.append("用户带高风险标签")
    if "new_account" in tag_set or "watchlist" in tag_set:
        hints.append("用户在观察名单")
    if int(profile.get("violation_count") or 0) > 0:
        hints.append(f"历史违规 {profile['violation_count']} 次")
    if int(profile.get("recent_report_count") or 0) >= 3:
        hints.append(f"近期被举报 {profile['recent_report_count']} 次")
    account_age = profile.get("account_age_days")
    if account_age is not None and int(account_age) <= 7:
        hints.append("新注册账号（≤7 天）")
    if restrictions.get("dominant"):
        hints.append(f"当前限制：{restrictions['dominant']}")
    elif active_penalty_count:
        hints.append(f"生效中处罚 {active_penalty_count} 条")
    elif historical_penalty_count:
        hints.append(f"历史处罚 {historical_penalty_count} 条（当前无限制）")
    return hints


async def build_author_assessment(
    item: dict[str, Any],
    *,
    tag_store: TagStore,
    penalty_store: PenaltyStore,
) -> dict[str, Any]:
    app_id = str(item.get("app_id") or "")
    user_id = str(item.get("author_user_id") or "")
    profile = _user_profile_from_item(item)
    content_metrics = _content_metrics(item)
    tags = await tag_store.list_tags(app_id, user_id) if user_id else []
    penalty_rows = await penalty_store.list_penalties(app_id, user_id) if user_id else []
    penalties = [_record_to_penalty(row) for row in penalty_rows]
    now = datetime.now(timezone.utc)
    restrictions = restrictions_payload(penalties, now)
    active = active_penalties(penalties, now)
    historical = [
        row
        for row in penalty_rows
        if row.get("status") not in (PenaltyStatus.REVOKED.value,)
    ]
    risk_hints = _build_risk_hints(
        tags=tags,
        profile=profile,
        restrictions=restrictions,
        active_penalty_count=len(active),
        historical_penalty_count=len(historical),
    )
    risk_level = "high" if "high_risk" in tags or restrictions.get("dominant") else "medium" if risk_hints else "low"
    return {
        "user_id": user_id or None,
        "tags": tags,
        "policy_bundle": item.get("policy_bundle"),
        "profile": profile,
        "metrics": profile,
        "content_metrics": content_metrics,
        "restrictions": restrictions,
        "penalties": _penalty_records(penalty_rows[:8]),
        "active_penalty_count": len(active),
        "historical_penalty_count": len(historical),
        "risk_hints": risk_hints,
        "risk_level": risk_level,
    }


def parent_author_relation(comment_author_id: str | None, parent_author_id: str | None) -> str | None:
    if not comment_author_id or not parent_author_id:
        return None
    return "same_author" if comment_author_id == parent_author_id else "different_author"
