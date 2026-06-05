"""SQLAlchemy async engine and session."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from cgrc.core.config import get_settings

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None
_schema_patches_ready = False
_schema_patch_lock = asyncio.Lock()


class Base(DeclarativeBase):
    pass


def get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database.resolved_url(),
            echo=settings.database.echo,
            pool_pre_ping=True,
        )
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(get_engine(), expire_on_commit=False)
    return _session_factory


async def ensure_schema_patches() -> list[tuple[str, str]]:
    """Idempotent dev SQLite patches (also runs after uvicorn --reload without lifespan)."""
    global _schema_patches_ready
    if _schema_patches_ready:
        return []
    async with _schema_patch_lock:
        if _schema_patches_ready:
            return []
        from cgrc.db.migrate import apply_schema_patches_sync

        engine = get_engine()
        async with engine.begin() as conn:
            added = await conn.run_sync(apply_schema_patches_sync)
        _schema_patches_ready = True
        return added


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    await ensure_schema_patches()
    factory = get_session_factory()
    async with factory() as session:
        yield session


async def init_db() -> None:
    from cgrc.models import (  # noqa: F401
        appeal,
        audit,
        content,
        governance_standard,
        platform,
        queue,
        review,
        strategy,
        strategy_version,
        user,
        webhook,
        wordlist,
    )

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await ensure_schema_patches()


async def close_db() -> None:
    global _engine, _session_factory, _schema_patches_ready
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None
        _schema_patches_ready = False


def reset_db_runtime() -> None:
    """Test helper: drop cached engine between tests."""
    global _engine, _session_factory, _schema_patches_ready
    _engine = None
    _session_factory = None
    _schema_patches_ready = False
