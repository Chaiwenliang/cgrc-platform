"""Human review queue orchestration — CAP-09."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncGenerator

from cgrc.core.enums import GovernanceDecision, ReviewStatus
from cgrc.services.content_store import ContentStore, DatabaseContentStore, get_memory_store, use_database_backend
from cgrc.services.audit_service import record_operation
from cgrc.services.exposure_service import initial_exposure_for_decision
from cgrc.services.governance_result import apply_human_review
from cgrc.services.review_store import DatabaseReviewStore, ReviewStore, get_memory_review_store


@asynccontextmanager
async def open_review_store() -> AsyncGenerator[ReviewStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseReviewStore(session)
    else:
        yield get_memory_review_store()


@asynccontextmanager
async def open_content_store() -> AsyncGenerator[ContentStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseContentStore(session)
    else:
        yield get_memory_store()


async def enqueue_human_review(
    review_store: ReviewStore,
    *,
    content_id: str,
    app_id: str,
    scene: str,
    hit_rule_id: str | None,
    policy_bundle: str | None,
    queue_key: str | None = None,
    model_hints: dict | None = None,
) -> dict | None:
    existing = await review_store.get_open_for_content(content_id)
    if existing:
        return existing
    return await review_store.create_review(
        content_id=content_id,
        app_id=app_id,
        scene=scene,
        hit_rule_id=hit_rule_id,
        policy_bundle=policy_bundle,
        queue_key=queue_key,
        model_hints=model_hints,
    )


async def maybe_enqueue_human_review(
    *,
    content_id: str,
    app_id: str,
    scene: str,
    hit_rule_id: str | None,
    policy_bundle: str | None,
    queue_key: str | None = None,
    model_hints: dict | None = None,
) -> dict | None:
    async with open_review_store() as review_store:
        return await enqueue_human_review(
            review_store,
            content_id=content_id,
            app_id=app_id,
            scene=scene,
            hit_rule_id=hit_rule_id,
            policy_bundle=policy_bundle,
            queue_key=queue_key,
            model_hints=model_hints,
        )


async def decide_review(
    review_store: ReviewStore,
    content_store: ContentStore,
    *,
    review_id: str,
    reviewer_id: str,
    approved: bool,
    note: str | None = None,
) -> dict:
    task = await review_store.get_by_id(review_id)
    if not task:
        raise KeyError("review not found")
    if task["status"] not in {ReviewStatus.PENDING.value, ReviewStatus.IN_PROGRESS.value}:
        raise ValueError("review already decided")

    content = await content_store.get_by_id(task["content_id"])
    if not content:
        raise KeyError("content not found")

    pub, auth, exp_tier = apply_human_review(approved)
    decision = GovernanceDecision.PASS if approved else GovernanceDecision.BLOCK
    tier_str, weight = initial_exposure_for_decision(decision.value, exp_tier)

    await content_store.apply_governance_decision(
        task["content_id"],
        public_visibility=pub.value,
        author_visibility=auth.value,
        decision=decision.value,
        hit_rule_id=task.get("hit_rule_id"),
        policy_bundle=task.get("policy_bundle"),
        exposure_tier=tier_str,
        exposure_weight=weight,
    )

    final_status = ReviewStatus.APPROVED if approved else ReviewStatus.REJECTED
    updated = await review_store.complete(
        review_id,
        status=final_status,
        reviewer_id=reviewer_id,
        note=note,
    )
    if not updated:
        raise ValueError("review already decided")

    await record_operation(
        app_id=task["app_id"],
        entity_type="content",
        entity_id=task["content_id"],
        action="review_decide",
        operator_id=reviewer_id,
        summary=f"人审{'通过' if approved else '拒绝'}",
        detail={"review_id": review_id, "decision": decision.value, "note": note},
    )

    return {
        "review_id": review_id,
        "content_id": task["content_id"],
        "status": updated["status"],
        "governance_decision": decision.value,
        "public_visibility": pub.value,
        "exposure_tier": tier_str,
        "exposure_weight": weight,
    }
