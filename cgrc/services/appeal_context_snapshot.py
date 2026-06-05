"""Build appeal context snapshot for human appeal workspace."""

from __future__ import annotations

from typing import Any

from cgrc.core.enums import AppealType
from cgrc.services.dashboard_service import _content_detail
from cgrc.services.review_author_assessment import build_author_assessment
from cgrc.services.review_content_snapshot import _with_stores
from cgrc.services.tag_store import TagStore
from cgrc.services.penalty_store import PenaltyStore


PENALTY_ACTION_LABELS: dict[str, str] = {
    "warn": "警告",
    "mute": "禁言",
    "post_ban": "禁发帖/评论",
    "login_ban": "封号",
    "ad_ban": "禁投广告",
    "rate_limit": "限流",
    "shadow_restrict": "影子限制",
    "review_escalate": "升级人审",
    "register_block": "禁止注册",
}


async def build_appeal_context_snapshot(
    appeal: dict[str, Any],
    *,
    penalty_store: PenaltyStore | None = None,
    content_store: Any | None = None,
    tag_store: TagStore | None = None,
) -> dict[str, Any]:
    snap: dict[str, Any] = {
        "appeal_type": appeal.get("appeal_type"),
        "user_id": appeal.get("user_id"),
        "target_id": appeal.get("target_id"),
        "reason": appeal.get("reason"),
        "machine_route": appeal.get("machine_route"),
        "machine_recommendation": appeal.get("machine_recommendation"),
        "machine_confidence": appeal.get("machine_confidence"),
        "queue_key": appeal.get("queue_key"),
        "policy_bundle": appeal.get("policy_bundle"),
        "created_at": appeal.get("created_at").isoformat()
        if hasattr(appeal.get("created_at"), "isoformat")
        else appeal.get("created_at"),
    }

    appeal_type = str(appeal.get("appeal_type") or "")
    target_id = str(appeal.get("target_id") or "")
    app_id = str(appeal.get("app_id") or "")
    user_id = str(appeal.get("user_id") or "")

    async def _author(tag_s: TagStore, penalty_s: PenaltyStore) -> dict[str, Any]:
        fake_item = {"app_id": app_id, "author_user_id": user_id, "payload": {"metadata": {}}}
        return await build_author_assessment(fake_item, tag_store=tag_s, penalty_store=penalty_s)

    if tag_store is not None and penalty_store is not None:
        snap["author_profile"] = await _author(tag_store, penalty_store)
    else:
        snap["author_profile"] = await _with_stores(_author)

    if appeal_type == AppealType.PENALTY.value and penalty_store is not None and target_id:
        row = await penalty_store.get_penalty(target_id)
        if row:
            snap["target_context"] = {
                "kind": "penalty",
                "penalty_id": row.get("id"),
                "action": row.get("action"),
                "action_label": PENALTY_ACTION_LABELS.get(str(row.get("action") or ""), row.get("action")),
                "status": row.get("status"),
                "reason_code": row.get("reason_code"),
                "source": row.get("source"),
                "expires_at": row.get("expires_at").isoformat()
                if hasattr(row.get("expires_at"), "isoformat")
                else row.get("expires_at"),
            }
    elif appeal_type == AppealType.CONTENT.value and content_store is not None and target_id:
        item = await content_store.get_by_id(target_id)
        if item:
            detail = _content_detail(item)
            payload = item.get("payload") if isinstance(item.get("payload"), dict) else {}
            snap["target_context"] = {
                "kind": "content",
                "content_id": detail.get("content_id"),
                "biz_content_id": detail.get("biz_content_id"),
                "scene": detail.get("scene"),
                "text_preview": detail.get("text_preview"),
                "governance_decision": detail.get("governance_decision"),
                "public_visibility": detail.get("public_visibility"),
                "hit_rule_id": detail.get("hit_rule_id"),
                "created_at": detail.get("created_at"),
                "metadata": payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {},
            }

    return snap
