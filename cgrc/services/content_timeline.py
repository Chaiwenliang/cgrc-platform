"""Content governance timeline — shared by trace API and review workspace."""

from __future__ import annotations

from typing import Any

from cgrc.services.dashboard_service import (
    _delivery_content_id,
    _governance_meta,
    _open_store,
    _ts,
)
from cgrc.services.policy_hit_detail import resolve_hit_detail
from cgrc.services.appeal_store import DatabaseAppealStore, get_memory_appeal_store
from cgrc.services.content_store import DatabaseContentStore, get_memory_store
from cgrc.services.review_store import DatabaseReviewStore, get_memory_review_store
from cgrc.services.webhook_store import DatabaseWebhookStore, get_memory_webhook_store

_STAGE_ORDER = {
    "submit": 0,
    "model": 10,
    "strategy": 20,
    "governance": 30,
    "review": 40,
    "webhook": 50,
    "appeal": 60,
    "audit": 70,
}


def _timeline_at_key(at: str | None) -> tuple[int, int, str]:
    if not at:
        return (0, 0, "")
    from datetime import datetime

    try:
        dt = datetime.fromisoformat(str(at).replace("Z", "+00:00"))
        return (int(dt.timestamp()), dt.microsecond, str(at))
    except ValueError:
        return (0, 0, str(at))


def _action_label(action: str | None) -> str:
    labels = {
        "review": "送人审",
        "block": "拦截",
        "pass": "放行",
        "notify": "通知",
    }
    if not action:
        return "—"
    return labels.get(action, action)


def _decision_label(decision: str | None) -> str:
    labels = {
        "review": "送人审",
        "block": "拦截",
        "pass": "放行",
    }
    if not decision:
        return "—"
    return labels.get(decision, decision)


def _visibility_label(visibility: str | None) -> str:
    labels = {
        "public": "公开可见",
        "hidden": "不可见",
        "self_only": "仅作者可见",
    }
    if not visibility:
        return "—"
    return labels.get(visibility, visibility)


def _build_timeline_events(
    *,
    item: dict[str, Any],
    reviews: list[dict[str, Any]],
    appeals: list[dict[str, Any]],
    deliveries: list[dict[str, Any]],
    audit_logs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    timeline: list[dict[str, Any]] = []

    def _push(*, at: Any, kind: str, title: str, detail: dict[str, Any] | None = None) -> None:
        timeline.append({"at": _ts(at), "kind": kind, "title": title, "detail": detail or {}})

    _push(
        at=item.get("created_at"),
        kind="submit",
        title="内容提交",
        detail={
            "scene": item.get("scene"),
            "biz_content_id": item.get("biz_content_id"),
            "author_user_id": item.get("author_user_id"),
        },
    )

    meta = _governance_meta(item)
    resolution = meta.get("governance_resolution")
    hit_detail = resolve_hit_detail(item)
    if isinstance(resolution, dict) or hit_detail:
        strategy_name = (
            (resolution or {}).get("strategy_name")
            or (resolution or {}).get("strategy_id")
            or "内置策略规则"
        )
        hit_rule = (resolution or {}).get("hit_rule_id") or item.get("hit_rule_id")
        disposition = (resolution or {}).get("disposition_action")
        title = hit_detail.get("summary") if hit_detail else f"命中策略：{strategy_name}"
        _push(
            at=item.get("updated_at") or item.get("created_at"),
            kind="strategy",
            title=str(title),
            detail={
                **(resolution if isinstance(resolution, dict) else {}),
                "strategy_name": strategy_name,
                "hit_rule_id": hit_rule,
                "policy_bundle": item.get("policy_bundle") or (resolution or {}).get("bundle"),
                "disposition_action": disposition,
                "disposition_label": _action_label(str(disposition) if disposition else None),
                "hit_detail": hit_detail or {},
            },
        )

    for step in (meta or {}).get("model_steps") or []:
        label = step.get("label") or "模型"
        rec = step.get("recommendation") or "—"
        mode = step.get("mode") or "—"
        _push(
            at=item.get("updated_at") or item.get("created_at"),
            kind="model",
            title=f"{label}：{rec}",
            detail={
                **step,
                "mode_label": mode,
            },
        )

    if item.get("governance_status") == "completed" and item.get("governance_decision"):
        decision = str(item.get("governance_decision"))
        visibility = item.get("public_visibility")
        _push(
            at=item.get("updated_at") or item.get("created_at"),
            kind="governance",
            title=f"机审处置：{_decision_label(decision)}",
            detail={
                "governance_decision": decision,
                "decision_label": _decision_label(decision),
                "public_visibility": visibility,
                "visibility_label": _visibility_label(str(visibility) if visibility else None),
                "hit_rule_id": item.get("hit_rule_id"),
                "policy_bundle": item.get("policy_bundle"),
                "exposure_tier": item.get("exposure_tier"),
                "hit_detail": hit_detail or {},
            },
        )

    for review in reviews:
        queue_key = review.get("queue_key") or "—"
        _push(
            at=review.get("created_at"),
            kind="review",
            title=f"进入人审队列：{queue_key}",
            detail={
                "review_id": review.get("id"),
                "status": review.get("status"),
                "queue_key": review.get("queue_key"),
                "policy_bundle": review.get("policy_bundle"),
                "hit_rule_id": review.get("hit_rule_id"),
                "model_hints": review.get("model_hints"),
            },
        )
        if review.get("assignee_id") and review.get("status") == "in_progress":
            _push(
                at=review.get("updated_at") or review.get("created_at"),
                kind="review",
                title=f"人审认领：{review.get('assignee_id')}",
                detail={
                    "review_id": review.get("id"),
                    "assignee_id": review.get("assignee_id"),
                    "status": review.get("status"),
                },
            )
        if review.get("decided_at"):
            _push(
                at=review.get("decided_at"),
                kind="review",
                title=f"人审结案：{review.get('status')}",
                detail={
                    "review_id": review.get("id"),
                    "assignee_id": review.get("assignee_id"),
                    "reviewer_note": review.get("reviewer_note"),
                    "status": review.get("status"),
                },
            )

    for appeal in appeals:
        _push(
            at=appeal.get("created_at"),
            kind="appeal",
            title=f"申诉提交：{appeal.get('status')}",
            detail={
                "appeal_id": appeal.get("id"),
                "user_id": appeal.get("user_id"),
                "reason": appeal.get("reason"),
                "machine_route": appeal.get("machine_route"),
                "queue_key": appeal.get("queue_key"),
                "model_hints": appeal.get("model_hints"),
            },
        )
        if appeal.get("decided_at"):
            _push(
                at=appeal.get("decided_at"),
                kind="appeal",
                title=f"申诉裁决：{appeal.get('status')}",
                detail={"appeal_id": appeal.get("id"), "assignee_id": appeal.get("assignee_id")},
            )

    for delivery in deliveries:
        _push(
            at=delivery.get("created_at"),
            kind="webhook",
            title=f"Webhook：{delivery.get('event_type')} → {delivery.get('status')}",
            detail={
                "delivery_id": delivery.get("id"),
                "event_type": delivery.get("event_type"),
                "status": delivery.get("status"),
                "attempts": delivery.get("attempts"),
                "last_error": delivery.get("last_error"),
            },
        )

    for log in audit_logs:
        _push(
            at=log.get("created_at"),
            kind="audit",
            title=log.get("summary") or log.get("action") or "操作记录",
            detail={
                "action": log.get("action"),
                "operator_id": log.get("operator_id"),
                "entity_type": log.get("entity_type"),
                "entity_id": log.get("entity_id"),
                **(log.get("detail") or {}),
            },
        )

    return timeline


async def _load_audit_logs(app_id: str, content_id: str) -> list[dict[str, Any]]:
    from cgrc.services.audit_log_store import (
        DatabaseAuditLogStore,
        get_memory_audit_log_store,
        use_database_backend as audit_use_db,
    )

    if audit_use_db():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            audit_store = DatabaseAuditLogStore(session)
            direct_logs = await audit_store.list_logs(
                app_id=app_id,
                entity_type="content",
                entity_id=content_id,
                limit=200,
            )
            direct_ids = {d["id"] for d in direct_logs}
            related_logs = [
                log
                for log in await audit_store.list_logs(app_id=app_id, limit=500)
                if log.get("id") not in direct_ids
                and (log.get("detail") or {}).get("content_id") == content_id
            ]
    else:
        audit_store = get_memory_audit_log_store()
        direct_logs = await audit_store.list_logs(
            app_id=app_id,
            entity_type="content",
            entity_id=content_id,
            limit=200,
        )
        direct_ids = {d["id"] for d in direct_logs}
        related_logs = [
            log
            for log in await audit_store.list_logs(app_id=app_id, limit=500)
            if log.get("id") not in direct_ids and (log.get("detail") or {}).get("content_id") == content_id
        ]
    audit_logs = direct_logs + related_logs
    audit_logs.sort(key=lambda x: x.get("created_at") or "", reverse=True)
    return audit_logs


async def build_content_timeline(
    app_id: str,
    content_id: str,
    *,
    item: dict[str, Any] | None = None,
    ascending: bool = False,
) -> list[dict[str, Any]]:
    if item is None:
        async with _open_store(DatabaseContentStore, get_memory_store) as content_store:
            item = await content_store.get_by_id(content_id)
    if not item or item.get("app_id") != app_id:
        raise KeyError("content not found")

    async with _open_store(DatabaseReviewStore, get_memory_review_store) as review_store:
        reviews = [
            r
            for r in await review_store.list_reviews(app_id=app_id, limit=1000)
            if r.get("content_id") == content_id
        ]
    async with _open_store(DatabaseAppealStore, get_memory_appeal_store) as appeal_store:
        appeals = [
            a
            for a in await appeal_store.list_appeals(app_id=app_id, limit=1000)
            if a.get("target_id") == content_id and a.get("appeal_type") == "content"
        ]
    async with _open_store(DatabaseWebhookStore, get_memory_webhook_store) as webhook_store:
        deliveries = [
            d
            for d in await webhook_store.list_deliveries(app_id=app_id, limit=1000)
            if _delivery_content_id(d) == content_id
        ]

    audit_logs = await _load_audit_logs(app_id, content_id)
    timeline = _build_timeline_events(
        item=item,
        reviews=reviews,
        appeals=appeals,
        deliveries=deliveries,
        audit_logs=audit_logs,
    )
    if ascending:
        timeline.sort(
            key=lambda x: (
                _timeline_at_key(x.get("at"))[0],
                _STAGE_ORDER.get(str(x.get("kind") or ""), 99),
                _timeline_at_key(x.get("at"))[1],
                x.get("title") or "",
            ),
        )
    else:
        timeline.sort(
            key=lambda x: (
                -_timeline_at_key(x.get("at"))[0],
                -_STAGE_ORDER.get(str(x.get("kind") or ""), 99),
                -_timeline_at_key(x.get("at"))[1],
                x.get("title") or "",
            ),
        )
    return timeline
