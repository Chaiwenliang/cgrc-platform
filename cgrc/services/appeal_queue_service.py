"""Appeal queue overview & task listing — CAP-26."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any

from cgrc.core.enums import AppealStatus, QueueKind
from cgrc.services.appeal_store import DatabaseAppealStore, get_memory_appeal_store, use_database_backend
from cgrc.services.queue_config_store import DatabaseQueueConfigStore, get_memory_queue_config_store
from cgrc.services.queue_matcher import item_matches_queue
from cgrc.services.review_queue_service import filter_reviews_by_time as filter_items_by_time


def _count_status(items: list[dict[str, Any]]) -> dict[str, int]:
    counter = Counter(str(i.get("status") or "unknown") for i in items)
    pending_human = counter.get(AppealStatus.PENDING_HUMAN.value, 0)
    claimed = sum(
        1
        for i in items
        if i.get("status") == AppealStatus.PENDING_HUMAN.value and i.get("assignee_id")
    )
    approved = counter.get(AppealStatus.APPROVED.value, 0)
    auto_rejected = sum(
        1
        for i in items
        if i.get("status") == AppealStatus.REJECTED.value and i.get("machine_route") == "auto_reject"
    )
    human_rejected = sum(
        1
        for i in items
        if i.get("status") == AppealStatus.REJECTED.value and i.get("machine_route") != "auto_reject"
    )
    return {
        "total": len(items),
        "pending_human": pending_human,
        "claimed": claimed,
        "unclaimed": pending_human - claimed,
        "in_progress": claimed,
        "awaiting": pending_human,
        "completed": approved + human_rejected,
        "approved": approved,
        "rejected": human_rejected,
        "auto_rejected": auto_rejected,
        "by_status": dict(counter),
    }


async def _load_appeal_queues(app_id: str) -> list[dict[str, Any]]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseQueueConfigStore(session)
            return await store.list_queues(app_id=app_id, queue_kind=QueueKind.APPEAL.value)
    return await get_memory_queue_config_store().list_queues(app_id=app_id, queue_kind=QueueKind.APPEAL.value)


async def _load_all_appeals(app_id: str, *, limit: int = 5000) -> list[dict[str, Any]]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseAppealStore(session)
            return await store.list_appeals(app_id=app_id, limit=limit)
    return await get_memory_appeal_store().list_appeals(app_id=app_id, limit=limit)


async def list_appeal_queue_overview(
    app_id: str,
    *,
    created_from: str | None = None,
    created_to: str | None = None,
) -> dict[str, Any]:
    queues = await _load_appeal_queues(app_id)
    appeals = filter_items_by_time(
        await _load_all_appeals(app_id),
        created_from=created_from,
        created_to=created_to,
    )
    rows: list[dict[str, Any]] = []
    for queue in queues:
        scoped = [i for i in appeals if item_matches_queue(i, queue, apply_status_filter=False)]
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


async def get_appeal_queue_by_key(app_id: str, queue_key: str) -> dict[str, Any] | None:
    queue = await _get_queue_by_key(app_id, queue_key)
    if not queue or queue.get("queue_kind") != QueueKind.APPEAL.value:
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


async def list_appeals_for_queue(
    app_id: str,
    queue_key: str,
    *,
    status: str | None = None,
    created_from: str | None = None,
    created_to: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    queue = await get_appeal_queue_by_key(app_id, queue_key)
    if not queue:
        raise KeyError("queue not found")
    items = await _load_all_appeals(app_id, limit=5000)
    items = filter_items_by_time(items, created_from=created_from, created_to=created_to)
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


def _item_created_at(item: dict[str, Any]) -> datetime | None:
    raw = item.get("created_at")
    if raw is None:
        return None
    if isinstance(raw, datetime):
        return raw if raw.tzinfo else raw.replace(tzinfo=timezone.utc)
    try:
        return datetime.fromisoformat(str(raw).replace("Z", "+00:00"))
    except ValueError:
        return None


def _fifo_sort(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        items,
        key=lambda i: _item_created_at(i) or datetime.min.replace(tzinfo=timezone.utc),
    )


async def next_appeal_for_queue(
    app_id: str,
    queue_key: str,
    reviewer_id: str,
    appeal_store: Any,
    *,
    exclude_appeal_id: str | None = None,
    auto_claim: bool = True,
) -> dict[str, Any]:
    """Pick the next workable appeal in queue order (FIFO) for streaming workbench."""
    queue = await get_appeal_queue_by_key(app_id, queue_key)
    if not queue:
        raise KeyError("queue not found")

    items = await _load_all_appeals(app_id, limit=5000)
    items = [i for i in items if item_matches_queue(i, queue, apply_status_filter=False)]
    stats = _count_status(items)

    open_status = AppealStatus.PENDING_HUMAN.value
    workable = [
        i
        for i in items
        if i.get("status") == open_status and i.get("id") != exclude_appeal_id
    ]

    mine = _fifo_sort([i for i in workable if i.get("assignee_id") == reviewer_id])
    if mine:
        return {
            "app_id": app_id,
            "queue": {
                "id": queue["id"],
                "queue_key": queue["queue_key"],
                "display_name": queue["display_name"],
                "description": queue.get("description"),
            },
            "stats": stats,
            "task": mine[0],
            "claimed": False,
        }

    unclaimed = _fifo_sort([i for i in workable if not i.get("assignee_id")])
    if unclaimed:
        task = unclaimed[0]
        claimed = False
        if auto_claim:
            claimed_item = await appeal_store.claim(task["id"], reviewer_id)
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
        "message": "当前队列已无待处理申诉",
    }
