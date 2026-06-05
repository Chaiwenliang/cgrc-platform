"""Seed a demo comment review case with rich author assessment data."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select

from cgrc.core.enums import Scene
from cgrc.models.content import ContentItem
from cgrc.services.content_store import ContentStore
from cgrc.services.governance_queue import schedule_governance
from cgrc.services.penalty_store import PenaltyStore
from cgrc.services.tag_store import TagStore

# 主题帖作者 vs 评论作者刻意区分，避免 demo 里「同人同时」造成误解
DEMO_PARENT_AUTHOR = "u-post-author"
DEMO_COMMENT_AUTHOR = "u-demo"
DEMO_PARENT_BIZ_ID = "demo-parent-for-comment-review"
DEMO_COMMENT_BIZ_ID = "demo-comment-review-task"

DEMO_COMMENT_PROFILE = {
    "account_age_days": 7,
    "followers": 12,
    "following": 89,
    "violation_count": 1,
    "recent_report_count": 2,
    "register_channel": "mobile",
}

DEMO_PARENT_PROFILE = {
    "account_age_days": 180,
    "followers": 1280,
    "following": 45,
    "violation_count": 0,
    "recent_report_count": 0,
    "register_channel": "web",
}

DEMO_COMMENT_METRICS = {"likes": 0, "reports": 1}


def _needs_profile(item: dict[str, Any]) -> bool:
    metadata = (item.get("payload") or {}).get("metadata") or {}
    profile = metadata.get("user_profile")
    return not isinstance(profile, dict) or not profile


async def _persist_item_fields(
    content_store: ContentStore,
    item: dict[str, Any],
    *,
    author_user_id: str | None = None,
    created_at: datetime | None = None,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    patched = dict(item)
    if payload is not None:
        patched["payload"] = payload
    if author_user_id is not None:
        patched["author_user_id"] = author_user_id
    if created_at is not None:
        patched["created_at"] = created_at

    cid = patched.get("content_id")
    if not cid:
        return patched

    if hasattr(content_store, "_items"):
        content_store._items[cid] = patched  # type: ignore[attr-defined]
        return patched

    if hasattr(content_store, "_session"):
        result = await content_store._session.execute(select(ContentItem).where(ContentItem.id == cid))  # type: ignore[attr-defined]
        row = result.scalar_one_or_none()
        if row:
            if payload is not None:
                row.payload_json = payload
            if author_user_id is not None:
                row.author_user_id = author_user_id
            if created_at is not None:
                row.created_at = created_at
            await content_store._session.commit()  # type: ignore[attr-defined]
            await content_store._session.refresh(row)  # type: ignore[attr-defined]
            return content_store._to_dict(row)  # type: ignore[attr-defined]
    return patched


async def _ensure_item_profile(
    content_store: ContentStore,
    item: dict[str, Any],
    profile: dict[str, Any],
    *,
    metrics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload = dict(item.get("payload") or {})
    if _needs_profile(item):
        metadata = dict(payload.get("metadata") or {})
        metadata["user_profile"] = profile
        payload["metadata"] = metadata
        item = await _persist_item_fields(content_store, item, payload=payload)

    cid = item.get("content_id")
    if metrics and cid and not (item.get("metrics") or {}).get("reports"):
        await content_store.update_exposure(
            cid,
            tier=str(item.get("exposure_tier") or "L0"),
            weight=float(item.get("exposure_weight") or 1.0),
            metrics=metrics,
        )
        refreshed = await content_store.get_by_id(cid)
        if refreshed:
            item = refreshed
    return item


async def _repair_demo_parent(content_store: ContentStore, item: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    item = await _ensure_item_profile(content_store, item, DEMO_PARENT_PROFILE)
    return await _persist_item_fields(
        content_store,
        item,
        author_user_id=DEMO_PARENT_AUTHOR,
        created_at=now - timedelta(hours=3),
    )


async def _repair_demo_comment(content_store: ContentStore, item: dict[str, Any]) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    item = await _ensure_item_profile(
        content_store,
        item,
        DEMO_COMMENT_PROFILE,
        metrics=DEMO_COMMENT_METRICS,
    )
    return await _persist_item_fields(
        content_store,
        item,
        author_user_id=DEMO_COMMENT_AUTHOR,
        created_at=now - timedelta(minutes=18),
    )


async def seed_demo_comment_review_case(
    *,
    app_id: str,
    content_store: ContentStore,
    tag_store: TagStore,
    penalty_store: PenaltyStore,
) -> dict[str, Any]:
    await tag_store.add_tag(
        app_id=app_id,
        user_id=DEMO_COMMENT_AUTHOR,
        tag_code="new_account",
        source="demo",
    )
    await tag_store.add_tag(
        app_id=app_id,
        user_id=DEMO_COMMENT_AUTHOR,
        tag_code="watchlist",
        source="demo",
    )

    existing_penalties = await penalty_store.list_penalties(app_id, DEMO_COMMENT_AUTHOR)
    if not any(p.get("action") == "warn" for p in existing_penalties):
        from cgrc.core.enums import PenaltyAction

        await penalty_store.apply_penalty(
            app_id=app_id,
            user_id=DEMO_COMMENT_AUTHOR,
            action=PenaltyAction.WARN,
            reason_code="spam_comment",
            source="demo",
        )

    parent = await content_store.get_by_idempotency(app_id, Scene.POST, DEMO_PARENT_BIZ_ID)
    if not parent:
        parent = await content_store.save_submit(
            app_id=app_id,
            scene=Scene.POST,
            biz_content_id=DEMO_PARENT_BIZ_ID,
            author_user_id=DEMO_PARENT_AUTHOR,
            payload={
                "text": "parent post for comment review demo",
                "images": [],
                "metadata": {"user_profile": DEMO_PARENT_PROFILE},
            },
        )
        schedule_governance(parent["content_id"])
    parent = await _repair_demo_parent(content_store, parent)

    comment = await content_store.get_by_idempotency(app_id, Scene.COMMENT, DEMO_COMMENT_BIZ_ID)
    if not comment:
        comment = await content_store.save_submit(
            app_id=app_id,
            scene=Scene.COMMENT,
            biz_content_id=DEMO_COMMENT_BIZ_ID,
            author_user_id=DEMO_COMMENT_AUTHOR,
            payload={
                "text": "looks suspect comment for human review",
                "images": [],
                "metadata": {
                    "parent_biz_content_id": DEMO_PARENT_BIZ_ID,
                    "parent_scene": "post",
                    "user_profile": DEMO_COMMENT_PROFILE,
                },
            },
        )
        await content_store.update_exposure(
            comment["content_id"],
            tier="L0",
            weight=1.0,
            metrics=DEMO_COMMENT_METRICS,
        )
        schedule_governance(comment["content_id"])
        comment = await content_store.get_by_id(comment["content_id"]) or comment
    comment = await _repair_demo_comment(content_store, comment)

    return {
        "app_id": app_id,
        "parent_content_id": parent.get("content_id"),
        "parent_author_user_id": parent.get("author_user_id"),
        "comment_content_id": comment.get("content_id"),
        "author_user_id": comment.get("author_user_id"),
        "seeded": True,
    }
