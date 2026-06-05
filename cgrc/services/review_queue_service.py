"""Review queue overview & task listing — CAP-25."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any

from cgrc.core.enums import QueueKind, ReviewStatus
from cgrc.services.queue_config_store import DatabaseQueueConfigStore, get_memory_queue_config_store
from cgrc.services.queue_matcher import item_matches_queue
from cgrc.services.review_store import DatabaseReviewStore, get_memory_review_store, use_database_backend


def _parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    text = value.strip()
    if len(text) == 10:
        text = f"{text}T00:00:00+00:00"
    try:
        dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def _item_created_at(item: dict[str, Any]) -> datetime | None:
    raw = item.get("created_at")
    if raw is None:
        return None
    if hasattr(raw, "isoformat"):
        dt = raw
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    return _parse_time(str(raw))


def filter_reviews_by_time(
    items: list[dict[str, Any]],
    *,
    created_from: str | None = None,
    created_to: str | None = None,
) -> list[dict[str, Any]]:
    start = _parse_time(created_from)
    end = _parse_time(created_to)
    if end and len((created_to or "").strip()) == 10:
        end = end.replace(hour=23, minute=59, second=59)
    out: list[dict[str, Any]] = []
    for item in items:
        at = _item_created_at(item)
        if start and (at is None or at < start):
            continue
        if end and (at is None or at > end):
            continue
        out.append(item)
    return out


def _count_status(items: list[dict[str, Any]]) -> dict[str, int]:
    counter = Counter(str(i.get("status") or "unknown") for i in items)
    pending = counter.get(ReviewStatus.PENDING.value, 0)
    in_progress = counter.get(ReviewStatus.IN_PROGRESS.value, 0)
    approved = counter.get(ReviewStatus.APPROVED.value, 0)
    rejected = counter.get(ReviewStatus.REJECTED.value, 0)
    return {
        "total": len(items),
        "pending": pending,
        "in_progress": in_progress,
        "awaiting": pending + in_progress,
        "completed": approved + rejected,
        "approved": approved,
        "rejected": rejected,
        "by_status": dict(counter),
    }


async def _load_review_queues(app_id: str) -> list[dict[str, Any]]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseQueueConfigStore(session)
            items = await store.list_queues(app_id=app_id, queue_kind=QueueKind.REVIEW.value)
    else:
        items = await get_memory_queue_config_store().list_queues(app_id=app_id, queue_kind=QueueKind.REVIEW.value)
    return items


async def _load_all_reviews(app_id: str, *, limit: int = 5000) -> list[dict[str, Any]]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseReviewStore(session)
            return await store.list_reviews(app_id=app_id, limit=limit)
    return await get_memory_review_store().list_reviews(app_id=app_id, limit=limit)


async def list_review_queue_overview(
    app_id: str,
    *,
    created_from: str | None = None,
    created_to: str | None = None,
) -> dict[str, Any]:
    queues = await _load_review_queues(app_id)
    reviews = filter_reviews_by_time(
        await _load_all_reviews(app_id),
        created_from=created_from,
        created_to=created_to,
    )
    rows: list[dict[str, Any]] = []
    for queue in queues:
        scoped = [i for i in reviews if item_matches_queue(i, queue, apply_status_filter=False)]
        stats = _count_status(scoped)
        rows.append(
            {
                "queue_id": queue["id"],
                "queue_key": queue["queue_key"],
                "display_name": queue["display_name"],
                "description": queue.get("description"),
                "enabled": queue.get("enabled", True),
                "priority": queue.get("priority", 100),
                **stats,
            }
        )
    rows.sort(key=lambda r: (r.get("priority", 100), r.get("queue_key", "")))
    return {
        "app_id": app_id,
        "filters": {"created_from": created_from, "created_to": created_to},
        "summary": {
            "queue_count": len(rows),
            "total_tasks": sum(r["total"] for r in rows),
            "awaiting": sum(r["awaiting"] for r in rows),
            "completed": sum(r["completed"] for r in rows),
        },
        "items": rows,
    }


async def get_review_queue_by_key(app_id: str, queue_key: str) -> dict[str, Any] | None:
    queue = await _get_queue_by_key(app_id, queue_key)
    if not queue or queue.get("queue_kind") != QueueKind.REVIEW.value:
        return None
    return queue


async def _get_queue_by_key(app_id: str, queue_key: str) -> dict[str, Any] | None:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseQueueConfigStore(session)
            return await store.get_by_key(app_id, queue_key)
    return await get_memory_queue_config_store().get_by_key(app_id, queue_key)


async def list_reviews_for_queue(
    app_id: str,
    queue_key: str,
    *,
    status: str | None = None,
    created_from: str | None = None,
    created_to: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    queue = await get_review_queue_by_key(app_id, queue_key)
    if not queue:
        raise KeyError("queue not found")
    items = await _load_all_reviews(app_id, limit=5000)
    items = filter_reviews_by_time(items, created_from=created_from, created_to=created_to)
    items = [i for i in items if item_matches_queue(i, queue, apply_status_filter=False)]
    stats = _count_status(items)
    if status:
        items = [i for i in items if i.get("status") == status]
    items.sort(key=lambda i: str(i.get("created_at") or ""), reverse=True)
    page = items[:limit]
    return {
        "app_id": app_id,
        "queue": {
            "id": queue["id"],
            "queue_key": queue["queue_key"],
            "display_name": queue["display_name"],
            "description": queue.get("description"),
        },
        "stats": stats,
        "filters": {
            "status": status,
            "created_from": created_from,
            "created_to": created_to,
        },
        "total": len(items),
        "items": page,
    }


def _fifo_sort(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        items,
        key=lambda i: _item_created_at(i) or datetime.min.replace(tzinfo=timezone.utc),
    )


async def next_review_for_queue(
    app_id: str,
    queue_key: str,
    reviewer_id: str,
    review_store: Any,
    *,
    exclude_review_id: str | None = None,
    auto_claim: bool = True,
) -> dict[str, Any]:
    """Pick the next workable review in queue order (FIFO) for streaming workbench."""
    queue = await get_review_queue_by_key(app_id, queue_key)
    if not queue:
        raise KeyError("queue not found")

    items = await _load_all_reviews(app_id, limit=5000)
    items = [i for i in items if item_matches_queue(i, queue, apply_status_filter=False)]
    stats = _count_status(items)

    open_statuses = {ReviewStatus.PENDING.value, ReviewStatus.IN_PROGRESS.value}
    workable = [
        i
        for i in items
        if i.get("status") in open_statuses and i.get("id") != exclude_review_id
    ]

    mine = _fifo_sort(
        [
            i
            for i in workable
            if i.get("status") == ReviewStatus.IN_PROGRESS.value and i.get("assignee_id") == reviewer_id
        ],
    )
    if mine:
        task = mine[0]
        return {
            "app_id": app_id,
            "queue": {
                "id": queue["id"],
                "queue_key": queue["queue_key"],
                "display_name": queue["display_name"],
                "description": queue.get("description"),
            },
            "stats": stats,
            "task": task,
            "claimed": False,
            "position": {"awaiting": stats["awaiting"], "index": 1},
        }

    pending = _fifo_sort([i for i in workable if i.get("status") == ReviewStatus.PENDING.value])
    if pending:
        task = pending[0]
        claimed = False
        if auto_claim:
            claimed_item = await review_store.claim(task["id"], reviewer_id)
            if claimed_item:
                task = claimed_item
                claimed = True
        return {
            "app_id": app_id,
            "queue": {
                "id": queue["id"],
                "queue_key": queue["queue_key"],
                "display_name": queue["display_name"],
                "description": queue.get("description"),
            },
            "stats": stats,
            "task": task,
            "claimed": claimed,
            "position": {"awaiting": stats["awaiting"], "index": 1},
        }

    return {
        "app_id": app_id,
        "queue": {
            "id": queue["id"],
            "queue_key": queue["queue_key"],
            "display_name": queue["display_name"],
            "description": queue.get("description"),
        },
        "stats": stats,
        "task": None,
        "claimed": False,
        "message": "当前队列已无待审任务",
    }
