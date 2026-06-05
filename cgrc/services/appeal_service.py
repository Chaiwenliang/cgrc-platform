"""Appeal queue orchestration — CAP-10."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from cgrc.core.enums import AppealStatus, AppealType, GovernanceDecision, PenaltyStatus
from cgrc.services.appeal import on_appeal_decided, on_appeal_submitted
from cgrc.services.appeal_pipeline import process_appeal_machine_review
from cgrc.services.audit_service import record_operation
from cgrc.services.appeal_store import AppealStore, DatabaseAppealStore, get_memory_appeal_store, use_database_backend
from cgrc.services.content_store import ContentStore, DatabaseContentStore, get_memory_store
from cgrc.services.exposure_service import initial_exposure_for_decision
from cgrc.services.governance_result import apply_human_review
from cgrc.services.penalty_store import DatabasePenaltyStore, PenaltyStore, get_memory_penalty_store
from cgrc.services.webhook_service import fire_webhook_event


@asynccontextmanager
async def open_appeal_store() -> AsyncGenerator[AppealStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseAppealStore(session)
    else:
        yield get_memory_appeal_store()


@asynccontextmanager
async def open_penalty_store() -> AsyncGenerator[PenaltyStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabasePenaltyStore(session)
    else:
        yield get_memory_penalty_store()


@asynccontextmanager
async def open_content_store() -> AsyncGenerator[ContentStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseContentStore(session)
    else:
        yield get_memory_store()


async def submit_appeal(
    appeal_store: AppealStore,
    penalty_store: PenaltyStore,
    content_store: ContentStore,
    *,
    app_id: str,
    user_id: str,
    appeal_type: str,
    target_id: str,
    reason: str,
) -> dict:
    existing = await appeal_store.get_open_for_target(appeal_type, target_id)
    if existing:
        raise ValueError("open appeal already exists for target")

    content: dict | None = None
    if appeal_type == AppealType.PENALTY.value:
        penalty = await penalty_store.get_penalty(target_id)
        if not penalty or penalty["app_id"] != app_id or penalty["user_id"] != user_id:
            raise KeyError("penalty not found")
        if penalty["status"] != PenaltyStatus.ACTIVE.value:
            raise ValueError("penalty not appealable")
        new_status = on_appeal_submitted(PenaltyStatus(penalty["status"]))
        await penalty_store.update_penalty_status(target_id, new_status)
    elif appeal_type == AppealType.CONTENT.value:
        content = await content_store.get_by_id(target_id)
        if not content or content["app_id"] != app_id:
            raise KeyError("content not found")
        if content.get("author_user_id") != user_id:
            raise ValueError("content not owned by user")
    else:
        raise ValueError("unsupported appeal type")

    appeal = await appeal_store.create_appeal(
        app_id=app_id,
        user_id=user_id,
        appeal_type=appeal_type,
        target_id=target_id,
        reason=reason,
    )

    machine = await process_appeal_machine_review(
        app_id=app_id,
        appeal_type=appeal_type,
        target_id=target_id,
        reason=reason,
        content=content,
    )
    final_status = machine["status"]

    updated = await appeal_store.update_machine_result(
        appeal["id"],
        recommendation=machine["recommendation"],
        confidence=machine["confidence"],
        route=machine["route"],
        status=final_status,
        extra=machine.get("extra"),
    )
    assert updated

    if final_status == AppealStatus.REJECTED and appeal_type == AppealType.PENALTY.value:
        restored = on_appeal_decided(AppealStatus.REJECTED, penalty_revoked=False)
        if restored:
            await penalty_store.update_penalty_status(target_id, restored)

    fire_webhook_event(
        app_id,
        "appeal.status_changed",
        {
            "appeal_id": updated["id"],
            "user_id": user_id,
            "appeal_type": appeal_type,
            "target_id": target_id,
            "status": updated["status"],
            "machine_route": updated.get("machine_route"),
        },
    )

    return updated


async def decide_appeal(
    appeal_store: AppealStore,
    penalty_store: PenaltyStore,
    content_store: ContentStore,
    *,
    appeal_id: str,
    reviewer_id: str,
    approved: bool,
    note: str | None = None,
) -> dict:
    appeal = await appeal_store.get_by_id(appeal_id)
    if not appeal:
        raise KeyError("appeal not found")
    if appeal["status"] != AppealStatus.PENDING_HUMAN.value:
        raise ValueError("appeal not pending human review")

    final_status = AppealStatus.APPROVED if approved else AppealStatus.REJECTED
    updated = await appeal_store.complete(
        appeal_id,
        status=final_status,
        reviewer_id=reviewer_id,
        note=note,
    )
    if not updated:
        raise ValueError("appeal not pending human review")

    outcome: dict = {
        "appeal_id": appeal_id,
        "status": updated["status"],
        "appeal_type": appeal["appeal_type"],
        "target_id": appeal["target_id"],
    }

    if appeal["appeal_type"] == AppealType.PENALTY.value:
        if approved:
            await penalty_store.revoke_penalty(appeal["target_id"])
            outcome["penalty_status"] = PenaltyStatus.REVOKED.value
        else:
            restored = on_appeal_decided(AppealStatus.REJECTED, penalty_revoked=False)
            if restored:
                await penalty_store.update_penalty_status(appeal["target_id"], restored)
            outcome["penalty_status"] = PenaltyStatus.ACTIVE.value
    elif appeal["appeal_type"] == AppealType.CONTENT.value and approved:
        pub, auth, exp_tier = apply_human_review(True)
        tier_str, weight = initial_exposure_for_decision(GovernanceDecision.PASS.value, exp_tier)
        content = await content_store.get_by_id(appeal["target_id"])
        await content_store.apply_governance_decision(
            appeal["target_id"],
            public_visibility=pub.value,
            author_visibility=auth.value,
            decision=GovernanceDecision.PASS.value,
            hit_rule_id=content.get("hit_rule_id") if content else None,
            policy_bundle=content.get("policy_bundle") if content else None,
            exposure_tier=tier_str,
            exposure_weight=weight,
        )
        outcome["public_visibility"] = pub.value
        outcome["governance_decision"] = GovernanceDecision.PASS.value

    fire_webhook_event(
        appeal["app_id"],
        "appeal.status_changed",
        {
            "appeal_id": appeal_id,
            "user_id": appeal["user_id"],
            "appeal_type": appeal["appeal_type"],
            "target_id": appeal["target_id"],
            "status": updated["status"],
            "reviewer_id": reviewer_id,
        },
    )

    await record_operation(
        app_id=appeal["app_id"],
        entity_type="appeal",
        entity_id=appeal_id,
        action="appeal_decide",
        operator_id=reviewer_id,
        summary=f"申诉{'批准' if approved else '驳回'}",
        detail={"decision": "approve" if approved else "reject", "note": note},
    )

    return outcome
