"""Dashboard aggregation — CAP-13."""

from __future__ import annotations

import csv
import io
from collections import Counter
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from cgrc.core.enums import AppealStatus, PenaltyStatus
from cgrc.services.appeal_store import AppealStore, DatabaseAppealStore, get_memory_appeal_store, use_database_backend
from cgrc.services.content_store import ContentStore, DatabaseContentStore, get_memory_store
from cgrc.services.penalty_store import DatabasePenaltyStore, PenaltyStore, get_memory_penalty_store
from cgrc.services.registration_store import DatabaseRegistrationStore, RegistrationStore, get_memory_registration_store
from cgrc.services.review_store import DatabaseReviewStore, ReviewStore, get_memory_review_store
from cgrc.services.strategy_store import DatabaseStrategyStore, StrategyStore, get_memory_strategy_store
from cgrc.services.webhook_store import DatabaseWebhookStore, WebhookStore, get_memory_webhook_store
from cgrc.services.wordlist_store import DatabaseWordlistStore, WordlistStore, get_memory_wordlist_store
from cgrc.services.strategy_config_builder import find_wordlist_keys


def _count_by(items: list[dict[str, Any]], key: str) -> dict[str, int]:
    counter: Counter[str] = Counter()
    for item in items:
        value = item.get(key)
        if value is not None:
            counter[str(value)] += 1
    return dict(counter)


@asynccontextmanager
async def _open_store(store_cls, memory_getter):
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield store_cls(session)
    else:
        yield memory_getter()


def _review_dashboard_stats(reviews: list[dict[str, Any]]) -> dict[str, Any]:
    pending = sum(1 for r in reviews if r.get("status") == "pending")
    in_progress = sum(1 for r in reviews if r.get("status") == "in_progress")
    return {
        "total": len(reviews),
        "by_status": _count_by(reviews, "status"),
        "pending": pending,
        "in_progress": in_progress,
        "awaiting": pending + in_progress,
    }


def _appeal_dashboard_stats(appeals: list[dict[str, Any]]) -> dict[str, Any]:
    pending_human = sum(1 for a in appeals if a.get("status") == AppealStatus.PENDING_HUMAN.value)
    claimed = sum(
        1
        for a in appeals
        if a.get("status") == AppealStatus.PENDING_HUMAN.value and a.get("assignee_id")
    )
    machine_rejected = sum(
        1
        for a in appeals
        if a.get("status") == AppealStatus.REJECTED.value and a.get("machine_route") == "auto_reject"
    )
    human_rejected = sum(
        1
        for a in appeals
        if a.get("status") == AppealStatus.REJECTED.value and a.get("machine_route") != "auto_reject"
    )
    approved = sum(1 for a in appeals if a.get("status") == AppealStatus.APPROVED.value)
    return {
        "total": len(appeals),
        "by_status": _count_by(appeals, "status"),
        "pending_human": pending_human,
        "unclaimed": pending_human - claimed,
        "claimed": claimed,
        "awaiting_human": pending_human,
        "machine_rejected": machine_rejected,
        "human_completed": approved + human_rejected,
        "by_machine_route": _count_by(
            [a for a in appeals if a.get("machine_route")],
            "machine_route",
        ),
    }


def _pct(part: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return round(part / total * 100, 1)


def _breakdown_with_pct(items: list[dict[str, Any]], key: str) -> dict[str, Any]:
    counts = _count_by(items, key)
    total = len(items)
    return {
        "counts": counts,
        "total": total,
        "percentages": {k: _pct(v, total) for k, v in counts.items()},
    }


def _ts(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _content_search_blob(item: dict[str, Any]) -> str:
    payload = item.get("payload") or {}
    text = payload.get("text") if isinstance(payload, dict) else ""
    parts = [
        item.get("content_id") or item.get("id") or "",
        item.get("biz_content_id") or "",
        item.get("author_user_id") or "",
        item.get("trace_id") or "",
        item.get("hit_rule_id") or "",
        str(text or ""),
    ]
    return " ".join(parts).lower()


def _contains(haystack: str | None, needle: str | None) -> bool:
    if not needle:
        return True
    if not haystack:
        return False
    return needle.lower() in haystack.lower()


def _content_strategy_fields(item: dict[str, Any]) -> tuple[str | None, str | None]:
    meta = _governance_meta(item)
    resolution = meta.get("governance_resolution")
    if not isinstance(resolution, dict):
        return None, None
    sid = resolution.get("strategy_id")
    name = resolution.get("strategy_name")
    return (str(sid) if sid else None, str(name) if name else None)


def _item_created_in_range(item: dict[str, Any], created_from: str | None, created_to: str | None) -> bool:
    if not created_from and not created_to:
        return True
    raw = item.get("created_at") or item.get("updated_at")
    if not raw:
        return False
    ts = str(raw)[:10]
    if created_from and ts < created_from[:10]:
        return False
    if created_to and ts > created_to[:10]:
        return False
    return True


def _delivery_content_id(delivery: dict[str, Any]) -> str | None:
    payload = delivery.get("payload_json") or {}
    data = payload.get("data") if isinstance(payload, dict) else None
    if isinstance(data, dict):
        cid = data.get("content_id")
        return str(cid) if cid else None
    return None


def _governance_meta(item: dict[str, Any]) -> dict[str, Any]:
    payload = item.get("payload") or {}
    if isinstance(payload, dict):
        meta = payload.get("_governance_meta")
        if isinstance(meta, dict):
            return meta
    return {}


def _content_detail(item: dict[str, Any]) -> dict[str, Any]:
    payload = item.get("payload") or {}
    text = payload.get("text") if isinstance(payload, dict) else None
    meta = _governance_meta(item)
    metadata = payload.get("metadata") if isinstance(payload, dict) else None
    if not isinstance(metadata, dict):
        metadata = {}
    images = payload.get("images") if isinstance(payload, dict) else None
    if not isinstance(images, list):
        images = []
    text_str = str(text or "")
    return {
        "content_id": item.get("content_id") or item.get("id"),
        "biz_content_id": item.get("biz_content_id"),
        "app_id": item.get("app_id"),
        "scene": item.get("scene"),
        "author_user_id": item.get("author_user_id"),
        "trace_id": item.get("trace_id"),
        "version": item.get("version"),
        "governance_decision": item.get("governance_decision"),
        "governance_status": item.get("governance_status"),
        "public_visibility": item.get("public_visibility"),
        "author_visibility": item.get("author_visibility"),
        "exposure_tier": item.get("exposure_tier"),
        "exposure_weight": item.get("exposure_weight"),
        "hit_rule_id": item.get("hit_rule_id"),
        "policy_bundle": item.get("policy_bundle"),
        "governance_resolution": meta.get("governance_resolution"),
        "metrics": item.get("metrics") or {},
        "text": text_str[:4000],
        "text_preview": text_str[:240],
        "images": [str(u) for u in images[:20]],
        "metadata": metadata,
        "created_at": _ts(item.get("created_at")),
        "updated_at": _ts(item.get("updated_at")),
    }


def _content_row(item: dict[str, Any]) -> dict[str, Any]:
    detail = _content_detail(item)
    strategy_id, strategy_name = _content_strategy_fields(item)
    return {
        "content_id": detail["content_id"],
        "biz_content_id": detail["biz_content_id"],
        "scene": detail["scene"],
        "author_user_id": detail["author_user_id"],
        "trace_id": detail["trace_id"],
        "governance_decision": detail["governance_decision"],
        "governance_status": detail["governance_status"],
        "public_visibility": detail["public_visibility"],
        "exposure_tier": detail["exposure_tier"],
        "exposure_weight": detail["exposure_weight"],
        "hit_rule_id": detail["hit_rule_id"],
        "policy_bundle": detail["policy_bundle"],
        "strategy_id": strategy_id,
        "strategy_name": strategy_name,
        "text_preview": detail["text_preview"][:120],
        "created_at": detail["created_at"],
        "updated_at": detail["updated_at"],
    }


async def list_recent_activity(app_id: str, *, limit: int = 30) -> dict[str, Any]:
    from cgrc.services.audit_log_store import (
        DatabaseAuditLogStore,
        get_memory_audit_log_store,
        use_database_backend as audit_use_db,
    )

    if audit_use_db():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseAuditLogStore(session)
            items = await store.list_logs(app_id=app_id, limit=limit)
    else:
        items = await get_memory_audit_log_store().list_logs(app_id=app_id, limit=limit)
    return {"app_id": app_id, "items": items}


async def list_webhook_drilldown(
    app_id: str,
    *,
    status: str | None = None,
    limit: int = 50,
) -> dict[str, Any]:
    async with _open_store(DatabaseWebhookStore, get_memory_webhook_store) as webhook_store:
        items = await webhook_store.list_deliveries(app_id=app_id, status=status, limit=limit)
    rows = [
        {
            "id": d["id"],
            "event_type": d["event_type"],
            "status": d["status"],
            "attempts": d.get("attempts", 0),
            "last_error": d.get("last_error"),
            "subscription_id": d.get("subscription_id"),
            "created_at": _ts(d.get("created_at")),
        }
        for d in items
    ]
    return {
        "app_id": app_id,
        "total": len(rows),
        "items": rows,
        "filters": {"status": status},
    }


async def list_content_drilldown(
    *,
    app_id: str,
    governance_decision: str | None = None,
    public_visibility: str | None = None,
    scene: str | None = None,
    governance_status: str | None = None,
    exposure_tier: str | None = None,
    q: str | None = None,
    content_id: str | None = None,
    biz_content_id: str | None = None,
    author_user_id: str | None = None,
    trace_id: str | None = None,
    hit_rule_id: str | None = None,
    policy_bundle: str | None = None,
    strategy_id: str | None = None,
    created_from: str | None = None,
    created_to: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    async with _open_store(DatabaseContentStore, get_memory_store) as content_store:
        items = await content_store.list_by_app(app_id)

    if governance_decision:
        items = [i for i in items if i.get("governance_decision") == governance_decision]
    if public_visibility:
        items = [i for i in items if i.get("public_visibility") == public_visibility]
    if scene:
        items = [i for i in items if i.get("scene") == scene]
    if governance_status:
        items = [i for i in items if i.get("governance_status") == governance_status]
    if exposure_tier:
        items = [i for i in items if i.get("exposure_tier") == exposure_tier]
    if content_id:
        items = [i for i in items if _contains(i.get("content_id") or i.get("id"), content_id)]
    if biz_content_id:
        items = [i for i in items if _contains(i.get("biz_content_id"), biz_content_id)]
    if author_user_id:
        items = [i for i in items if _contains(i.get("author_user_id"), author_user_id)]
    if trace_id:
        items = [i for i in items if _contains(i.get("trace_id"), trace_id)]
    if hit_rule_id:
        items = [i for i in items if _contains(i.get("hit_rule_id"), hit_rule_id)]
    if policy_bundle:
        items = [i for i in items if _contains(i.get("policy_bundle"), policy_bundle)]
    if strategy_id:
        items = [
            i
            for i in items
            if _contains(_content_strategy_fields(i)[0], strategy_id)
            or _contains(_content_strategy_fields(i)[1], strategy_id)
        ]
    if created_from or created_to:
        items = [i for i in items if _item_created_in_range(i, created_from, created_to)]
    if q:
        needle = q.lower()
        items = [i for i in items if needle in _content_search_blob(i)]

    items.sort(key=lambda x: str(x.get("updated_at") or x.get("created_at") or ""), reverse=True)
    total = len(items)
    page = items[offset : offset + limit]

    return {
        "app_id": app_id,
        "total": total,
        "offset": offset,
        "limit": limit,
        "items": [_content_row(i) for i in page],
        "filters": {
            "governance_decision": governance_decision,
            "public_visibility": public_visibility,
            "scene": scene,
            "governance_status": governance_status,
            "exposure_tier": exposure_tier,
            "q": q,
            "content_id": content_id,
            "biz_content_id": biz_content_id,
            "author_user_id": author_user_id,
            "trace_id": trace_id,
            "hit_rule_id": hit_rule_id,
            "policy_bundle": policy_bundle,
            "strategy_id": strategy_id,
            "created_from": created_from,
            "created_to": created_to,
        },
    }


CONTENT_EXPORT_COLUMNS: tuple[tuple[str, str], ...] = (
    ("content_id", "content_id"),
    ("biz_content_id", "biz_content_id"),
    ("scene", "scene"),
    ("author_user_id", "author_user_id"),
    ("trace_id", "trace_id"),
    ("governance_decision", "governance_decision"),
    ("governance_status", "governance_status"),
    ("public_visibility", "public_visibility"),
    ("exposure_tier", "exposure_tier"),
    ("exposure_weight", "exposure_weight"),
    ("hit_rule_id", "hit_rule_id"),
    ("policy_bundle", "policy_bundle"),
    ("text_preview", "text_preview"),
    ("created_at", "created_at"),
    ("updated_at", "updated_at"),
)


async def export_content_drilldown_csv(
    *,
    app_id: str,
    governance_decision: str | None = None,
    public_visibility: str | None = None,
    scene: str | None = None,
    governance_status: str | None = None,
    exposure_tier: str | None = None,
    q: str | None = None,
    content_id: str | None = None,
    biz_content_id: str | None = None,
    author_user_id: str | None = None,
    trace_id: str | None = None,
    hit_rule_id: str | None = None,
    policy_bundle: str | None = None,
    strategy_id: str | None = None,
    created_from: str | None = None,
    created_to: str | None = None,
    limit: int = 2000,
) -> str:
    """Export filtered content rows as CSV (UTF-8 with BOM for Excel)."""
    data = await list_content_drilldown(
        app_id=app_id,
        governance_decision=governance_decision,
        public_visibility=public_visibility,
        scene=scene,
        governance_status=governance_status,
        exposure_tier=exposure_tier,
        q=q,
        content_id=content_id,
        biz_content_id=biz_content_id,
        author_user_id=author_user_id,
        trace_id=trace_id,
        hit_rule_id=hit_rule_id,
        policy_bundle=policy_bundle,
        strategy_id=strategy_id,
        created_from=created_from,
        created_to=created_to,
        limit=min(limit, 5000),
        offset=0,
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([label for _, label in CONTENT_EXPORT_COLUMNS])
    for row in data["items"]:
        writer.writerow([row.get(key, "") for key, _ in CONTENT_EXPORT_COLUMNS])
    return "\ufeff" + buf.getvalue()


async def list_registration_drilldown(
    app_id: str,
    *,
    limit: int = 50,
) -> dict[str, Any]:
    async with _open_store(DatabaseRegistrationStore, get_memory_registration_store) as registration_store:
        items = await registration_store.list_by_app(app_id, limit=limit)
    rows = [
        {
            "id": e["id"],
            "user_id": e["user_id"],
            "decision": e.get("decision"),
            "ip": e.get("ip"),
            "channel": e.get("channel"),
            "created_at": _ts(e.get("created_at")),
        }
        for e in items
    ]
    return {
        "app_id": app_id,
        "total": len(rows),
        "items": rows,
        "by_decision": _breakdown_with_pct(items, "decision"),
    }


def _strategy_config(strategy: dict[str, Any]) -> dict[str, Any]:
    config = strategy.get("config_json")
    if isinstance(config, dict):
        return config
    config = strategy.get("config")
    return config if isinstance(config, dict) else {}


def _strategy_refs_by_wordlist(strategies: list[dict[str, Any]]) -> dict[str, list[str]]:
    refs: dict[str, list[str]] = {}
    for strategy in strategies:
        name = strategy.get("name") or strategy.get("id") or ""
        for key in find_wordlist_keys(_strategy_config(strategy)):
            bucket = refs.setdefault(key, [])
            if name and name not in bucket:
                bucket.append(name)
    return refs


def _wordlist_breakdown(wordlists: list[dict[str, Any]]) -> dict[str, Any]:
    """按词库 list_key 统计词条条数（非词库张数）。"""
    counts = {w["list_key"]: len(w.get("words") or []) for w in wordlists if w.get("list_key")}
    total_words = sum(counts.values())
    return {
        "counts": counts,
        "total": total_words,
        "unit": "words",
        "percentages": {k: _pct(v, total_words) for k, v in counts.items()},
    }


async def list_wordlist_drilldown(
    app_id: str,
    *,
    limit: int = 50,
) -> dict[str, Any]:
    async with _open_store(DatabaseWordlistStore, get_memory_wordlist_store) as wordlist_store:
        wordlists = await wordlist_store.list_by_app(app_id)
    async with _open_store(DatabaseStrategyStore, get_memory_strategy_store) as strategy_store:
        strategies = await strategy_store.list_strategies(app_id=app_id)
    refs = _strategy_refs_by_wordlist(strategies)
    rows = [
        {
            "id": wl["id"],
            "list_key": wl.get("list_key"),
            "display_name": wl.get("display_name"),
            "word_count": len(wl.get("words") or []),
            "enabled": wl.get("enabled", True),
            "strategy_refs": refs.get(wl.get("list_key") or "", []),
            "description": wl.get("description"),
            "updated_at": _ts(wl.get("updated_at")),
        }
        for wl in wordlists[:limit]
    ]
    enabled = sum(1 for wl in wordlists if wl.get("enabled", True))
    total_words = sum(len(wl.get("words") or []) for wl in wordlists)
    referenced = sum(1 for wl in wordlists if refs.get(wl.get("list_key") or ""))
    return {
        "app_id": app_id,
        "total": len(wordlists),
        "enabled": enabled,
        "total_words": total_words,
        "referenced": referenced,
        "by_list_key": _wordlist_breakdown(wordlists),
        "items": rows,
    }


async def get_content_trace(app_id: str, content_id: str) -> dict[str, Any]:
    from cgrc.services.audit_log_store import (
        DatabaseAuditLogStore,
        get_memory_audit_log_store,
        use_database_backend as audit_use_db,
    )
    from cgrc.services.content_timeline import build_content_timeline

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
            related_logs = [
                log
                for log in await audit_store.list_logs(app_id=app_id, limit=500)
                if log.get("id") not in {d["id"] for d in direct_logs}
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

    timeline = await build_content_timeline(app_id, content_id, item=item, ascending=False)

    return {
        "app_id": app_id,
        "content": _content_detail(item),
        "reviews": [
            {
                "id": r.get("id"),
                "status": r.get("status"),
                "hit_rule_id": r.get("hit_rule_id"),
                "policy_bundle": r.get("policy_bundle"),
                "queue_key": r.get("queue_key"),
                "model_hints": r.get("model_hints"),
                "assignee_id": r.get("assignee_id"),
                "reviewer_note": r.get("reviewer_note"),
                "created_at": _ts(r.get("created_at")),
                "decided_at": _ts(r.get("decided_at")),
            }
            for r in reviews
        ],
        "appeals": [
            {
                "id": a.get("id"),
                "user_id": a.get("user_id"),
                "status": a.get("status"),
                "reason": a.get("reason"),
                "machine_route": a.get("machine_route"),
                "queue_key": a.get("queue_key"),
                "model_hints": a.get("model_hints"),
                "created_at": _ts(a.get("created_at")),
                "decided_at": _ts(a.get("decided_at")),
            }
            for a in appeals
        ],
        "webhook_deliveries": [
            {
                "id": d.get("id"),
                "event_type": d.get("event_type"),
                "status": d.get("status"),
                "attempts": d.get("attempts"),
                "last_error": d.get("last_error"),
                "created_at": _ts(d.get("created_at")),
            }
            for d in deliveries
        ],
        "audit_logs": audit_logs,
        "timeline": timeline,
    }


async def build_dashboard_summary(app_id: str) -> dict[str, Any]:
    async with _open_store(DatabaseContentStore, get_memory_store) as content_store:
        content_items = await content_store.list_by_app(app_id)
    async with _open_store(DatabaseReviewStore, get_memory_review_store) as review_store:
        reviews = await review_store.list_reviews(app_id=app_id, limit=1000)
    async with _open_store(DatabaseAppealStore, get_memory_appeal_store) as appeal_store:
        appeals = await appeal_store.list_appeals(app_id=app_id, limit=1000)
    async with _open_store(DatabasePenaltyStore, get_memory_penalty_store) as penalty_store:
        penalties = await penalty_store.list_by_app(app_id)
    async with _open_store(DatabaseWebhookStore, get_memory_webhook_store) as webhook_store:
        deliveries = await webhook_store.list_deliveries(app_id=app_id, limit=1000)
    async with _open_store(DatabaseStrategyStore, get_memory_strategy_store) as strategy_store:
        strategies = await strategy_store.list_strategies(app_id=app_id)
    async with _open_store(DatabaseRegistrationStore, get_memory_registration_store) as registration_store:
        registration_total = await registration_store.count_by_app(app_id)
        registration_items = await registration_store.list_by_app(app_id, limit=1000)
    async with _open_store(DatabaseWordlistStore, get_memory_wordlist_store) as wordlist_store:
        wordlists = await wordlist_store.list_by_app(app_id)

    wordlist_refs = _strategy_refs_by_wordlist(strategies)
    wordlist_enabled = sum(1 for wl in wordlists if wl.get("enabled", True))
    wordlist_total_words = sum(len(wl.get("words") or []) for wl in wordlists)

    active_penalties = [
        p for p in penalties if p["status"] in (PenaltyStatus.ACTIVE.value, PenaltyStatus.APPEALING.value)
    ]

    return {
        "app_id": app_id,
        "content": {
            "total": len(content_items),
            "by_decision": _breakdown_with_pct(content_items, "governance_decision"),
            "by_visibility": _breakdown_with_pct(content_items, "public_visibility"),
            "by_scene": _breakdown_with_pct(content_items, "scene"),
            "by_governance_status": _breakdown_with_pct(content_items, "governance_status"),
            "by_exposure_tier": _breakdown_with_pct(content_items, "exposure_tier"),
        },
        "reviews": _review_dashboard_stats(reviews),
        "appeals": _appeal_dashboard_stats(appeals),
        "penalties": {
            "total": len(penalties),
            "active": len(active_penalties),
            "by_action": _count_by(active_penalties, "action"),
            "by_status": _count_by(penalties, "status"),
        },
        "webhooks": {
            "total_deliveries": len(deliveries),
            "by_status": _count_by(deliveries, "status"),
            "failed": sum(1 for d in deliveries if d["status"] == "failed"),
        },
        "strategies": {
            "total": len(strategies),
            "by_status": _count_by(strategies, "status"),
            "active": sum(1 for s in strategies if s["status"] == "active"),
        },
        "registration": {
            "total_events": registration_total,
            "by_decision": _breakdown_with_pct(registration_items, "decision"),
        },
        "wordlists": {
            "total": len(wordlists),
            "enabled": wordlist_enabled,
            "total_words": wordlist_total_words,
            "referenced": sum(1 for wl in wordlists if wordlist_refs.get(wl.get("list_key") or "")),
            "by_list_key": _wordlist_breakdown(wordlists),
        },
        "drilldowns": {
            "content": "/dashboard/content",
            "reviews": "/reviews",
            "appeals": "/appeals",
            "webhooks": "/dashboard/webhooks",
            "registrations": "/dashboard/registrations",
            "wordlists": "/dashboard/wordlists",
        },
    }
