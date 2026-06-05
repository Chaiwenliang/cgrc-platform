"""Word list sync helpers — CAP-21."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from cgrc.services.strategy_config_builder import find_wordlist_keys
from cgrc.services.wordlist_registry import refresh_app, remove_wordlist, set_wordlist
from cgrc.services.wordlist_store import DatabaseWordlistStore, WordlistStore, get_memory_wordlist_store, use_database_backend


@asynccontextmanager
async def open_wordlist_store() -> AsyncGenerator[WordlistStore, None]:
    if use_database_backend():
        from cgrc.db.session import get_session_factory

        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseWordlistStore(session)
    else:
        yield get_memory_wordlist_store()


async def sync_wordlist_to_registry(record: dict[str, Any]) -> None:
    if not record.get("enabled", True):
        remove_wordlist(record["app_id"], record["list_key"])
        return
    set_wordlist(record["app_id"], record["list_key"], record.get("words") or [])


async def sync_app_wordlists_to_registry(app_id: str) -> None:
    async with open_wordlist_store() as store:
        items = await store.list_by_app(app_id)
    refresh_app(
        app_id,
        {i["list_key"]: i.get("words") or [] for i in items if i.get("enabled", True)},
    )


async def sync_strategy_wordlists(app_id: str, config: dict[str, Any]) -> None:
    keys = find_wordlist_keys(config)
    if not keys:
        return
    async with open_wordlist_store() as store:
        for key in keys:
            record = await store.get_by_key(app_id, key)
            if record:
                await sync_wordlist_to_registry(record)
