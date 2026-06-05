"""Registration check + notify orchestration — CAP-08."""

from __future__ import annotations

import uuid
from typing import Any

from cgrc.core.enums import RegistrationDecision
from cgrc.services.registration_engine import evaluate_registration
from cgrc.services.registration_store import RegistrationStore
from cgrc.services.routing_registry import DEFAULT_BUNDLE
from cgrc.services.tag_store import TagStore


async def build_register_context(
    store: RegistrationStore,
    app_id: str,
    context: dict[str, Any],
) -> dict[str, Any]:
    ip = context.get("ip")
    phone_hash = context.get("phone_hash")
    device_id = context.get("device_id")
    ip_count = await store.count_registrations_by_ip(app_id, ip) if ip else 0
    return {
        "register": {
            "ip": ip,
            "phone_hash": phone_hash,
            "device_id": device_id,
            "ip_blocked": await store.is_blocked(app_id, "ip", ip) if ip else False,
            "phone_blocked": await store.is_blocked(app_id, "phone_hash", phone_hash) if phone_hash else False,
            "device_blocked": await store.is_blocked(app_id, "device_id", device_id) if device_id else False,
            "ip_registration_count": ip_count,
        }
    }


async def check_registration(
    store: RegistrationStore,
    *,
    app_id: str,
    context: dict[str, Any],
) -> dict[str, Any]:
    eval_context = await build_register_context(store, app_id, context)
    decision, hit_rule_id, tags = evaluate_registration(eval_context)
    return {
        "decision": decision.value,
        "hit_rule_id": hit_rule_id,
        "trace_id": str(uuid.uuid4()),
        "policy_bundle": DEFAULT_BUNDLE,
        "tags_on_notify": tags,
    }


async def notify_registration(
    store: RegistrationStore,
    tag_store: TagStore,
    *,
    app_id: str,
    user_id: str,
    context: dict[str, Any],
    decision: RegistrationDecision | str,
    tags_on_notify: list[str] | None = None,
) -> dict[str, Any]:
    if isinstance(decision, str):
        decision = RegistrationDecision(decision)
    if decision == RegistrationDecision.BLOCK:
        raise ValueError("blocked registration cannot be notified")

    record = await store.record_registration(
        app_id=app_id,
        user_id=user_id,
        ip=context.get("ip"),
        device_id=context.get("device_id"),
        phone_hash=context.get("phone_hash"),
        channel=context.get("channel"),
        decision=decision.value,
    )
    applied_tags: list[str] = []
    for tag in tags_on_notify or []:
        await tag_store.add_tag(app_id=app_id, user_id=user_id, tag_code=tag, source="registration")
        applied_tags.append(tag)

    return {
        "user_id": user_id,
        "app_id": app_id,
        "recorded": True,
        "event_id": record["id"],
        "applied_tags": applied_tags,
        "policy_bundle": DEFAULT_BUNDLE,
    }
