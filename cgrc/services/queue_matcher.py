"""Queue matching helpers — CAP-16."""

from __future__ import annotations

from typing import Any


def item_matches_queue(
    item: dict[str, Any],
    queue: dict[str, Any],
    *,
    apply_status_filter: bool = True,
) -> bool:
    if not queue.get("enabled", True):
        return False
    pinned = item.get("queue_key")
    if pinned:
        return str(pinned) == str(queue.get("queue_key"))
    kind = queue.get("queue_kind")
    scenes = queue.get("match_scenes") or []
    if scenes:
        if kind == "appeal":
            if item.get("appeal_type") not in scenes:
                return False
        elif item.get("scene") not in scenes:
            return False
    bundles = queue.get("match_policy_bundles") or []
    if bundles:
        bundle = item.get("policy_bundle") or item.get("machine_route")
        if bundle not in bundles:
            return False
    if apply_status_filter:
        statuses = queue.get("match_statuses") or []
        if statuses and item.get("status") not in statuses:
            return False
    return True


def filter_by_queue(items: list[dict[str, Any]], queue: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not queue:
        return items
    return [i for i in items if item_matches_queue(i, queue)]
