"""Build content snapshot for human review workspace."""

from __future__ import annotations

from typing import Any

from cgrc.core.enums import Scene
from cgrc.services.content_timeline import build_content_timeline
from cgrc.services.dashboard_service import _content_detail, _governance_meta
from cgrc.services.penalty_store import DatabasePenaltyStore, PenaltyStore, get_memory_penalty_store, use_database_backend
from cgrc.services.policy_hit_detail import resolve_hit_detail
from cgrc.services.review_author_assessment import build_author_assessment, parent_author_relation
from cgrc.services.tag_store import DatabaseTagStore, TagStore, get_memory_tag_store


def _open_tag_store():
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        return get_session_factory(), DatabaseTagStore
    return None, get_memory_tag_store


def _open_penalty_store():
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        return get_session_factory(), DatabasePenaltyStore
    return None, get_memory_penalty_store()


async def _with_stores(coro):
    factory, _tag_cls = _open_tag_store()
    if factory is not None:
        async with factory() as session:
            return await coro(DatabaseTagStore(session), DatabasePenaltyStore(session))
    return await coro(get_memory_tag_store(), get_memory_penalty_store())


def _payload_dict(item: dict[str, Any]) -> dict[str, Any]:
    raw = item.get("payload")
    return raw if isinstance(raw, dict) else {}


def _resolve_parent_scene(raw: Any) -> Scene:
    if isinstance(raw, str):
        try:
            return Scene(raw)
        except ValueError:
            pass
    return Scene.POST


async def build_review_content_snapshot(
    item: dict[str, Any],
    *,
    content_store: Any | None = None,
) -> dict[str, Any]:
    detail = dict(_content_detail(item))
    payload = _payload_dict(item)
    metadata = payload.get("metadata")
    if not isinstance(metadata, dict):
        metadata = {}
    detail["metadata"] = metadata
    meta = _governance_meta(item)
    detail["model_steps"] = meta.get("model_steps") or []
    detail["hit_detail"] = resolve_hit_detail(item)

    async def _build(tag_store: TagStore, penalty_store: PenaltyStore) -> dict[str, Any]:
        author_assessment = await build_author_assessment(item, tag_store=tag_store, penalty_store=penalty_store)
        detail["author_profile"] = author_assessment
        return author_assessment

    author_assessment = await _with_stores(_build)

    parent_biz = metadata.get("parent_biz_content_id") or metadata.get("target_biz_content_id")
    if item.get("scene") == Scene.COMMENT.value and parent_biz and content_store is not None:
        parent_scene = _resolve_parent_scene(metadata.get("parent_scene"))
        parent_item = await content_store.get_by_idempotency(
            item["app_id"],
            parent_scene,
            str(parent_biz),
        )
        if parent_item:
            parent_detail = _content_detail(parent_item)

            async def _parent(tag_store: TagStore, penalty_store: PenaltyStore) -> dict[str, Any]:
                return await build_author_assessment(parent_item, tag_store=tag_store, penalty_store=penalty_store)

            parent_assessment = await _with_stores(_parent)
            detail["parent_context"] = {
                "scene": parent_detail.get("scene"),
                "biz_content_id": parent_detail.get("biz_content_id"),
                "content_id": parent_detail.get("content_id"),
                "text_preview": parent_detail.get("text_preview"),
                "author_user_id": parent_detail.get("author_user_id"),
                "created_at": parent_detail.get("created_at"),
                "author_profile": parent_assessment,
            }
            relation = parent_author_relation(
                author_assessment.get("user_id"),
                parent_detail.get("author_user_id"),
            )
            if relation:
                detail["author_profile"] = {
                    **author_assessment,
                    "parent_author_relation": relation,
                }

    app_id = item.get("app_id")
    content_id = item.get("content_id") or item.get("id")
    if app_id and content_id:
        try:
            detail["governance_timeline"] = await build_content_timeline(
                str(app_id),
                str(content_id),
                item=item,
                ascending=True,
            )
        except KeyError:
            detail["governance_timeline"] = []

    return detail
