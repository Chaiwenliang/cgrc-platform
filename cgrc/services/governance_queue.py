"""Async governance task scheduling (in-process; Redis/Celery in production scale-up)."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from cgrc.core.enums import GovernanceStatus
from cgrc.services.content_store import ContentStore, DatabaseContentStore, get_memory_store, use_database_backend
from cgrc.services.governance_pipeline import run_governance_pipeline

logger = logging.getLogger(__name__)


@asynccontextmanager
async def open_content_store() -> AsyncGenerator[ContentStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseContentStore(session)
    else:
        yield get_memory_store()


async def process_governance(content_id: str) -> None:
    try:
        async with open_content_store() as store:
            await store.update_governance_status(content_id, GovernanceStatus.PROCESSING)
            await run_governance_pipeline(store, content_id)
            await store.update_governance_status(content_id, GovernanceStatus.COMPLETED)
    except Exception:
        logger.exception("governance failed for %s", content_id)
        try:
            async with open_content_store() as store:
                await store.update_governance_status(content_id, GovernanceStatus.FAILED)
        except Exception:
            logger.exception("failed to mark governance failed for %s", content_id)


def schedule_governance(content_id: str) -> None:
    """Non-blocking: submit API returns before governance finishes."""
    asyncio.create_task(process_governance(content_id))
