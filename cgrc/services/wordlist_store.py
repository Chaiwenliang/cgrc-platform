"""Word list persistence — CAP-21."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings


class WordlistStore(ABC):
    @abstractmethod
    async def create(
        self,
        *,
        app_id: str,
        list_key: str,
        display_name: str,
        words: list[str],
        description: str | None = None,
        enabled: bool = True,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def get_by_id(self, wordlist_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def get_by_key(self, app_id: str, list_key: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def list_by_app(self, app_id: str) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def update(
        self,
        wordlist_id: str,
        *,
        display_name: str | None = None,
        description: str | None = None,
        words: list[str] | None = None,
        enabled: bool | None = None,
    ) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def delete(self, wordlist_id: str) -> bool:
        ...


def _normalize_words(words: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for raw in words:
        word = str(raw).strip()
        if word and word not in seen:
            seen.add(word)
            out.append(word)
    return out


class MemoryWordlistStore(WordlistStore):
    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}

    def clear(self) -> None:
        self._items.clear()

    async def create(
        self,
        *,
        app_id: str,
        list_key: str,
        display_name: str,
        words: list[str],
        description: str | None = None,
        enabled: bool = True,
    ) -> dict[str, Any]:
        if await self.get_by_key(app_id, list_key):
            raise ValueError("wordlist key already exists")
        now = datetime.now(timezone.utc).isoformat()
        record = {
            "id": str(uuid.uuid4()),
            "app_id": app_id,
            "list_key": list_key,
            "display_name": display_name,
            "description": description,
            "words": _normalize_words(words),
            "enabled": enabled,
            "created_at": now,
            "updated_at": now,
        }
        self._items[record["id"]] = record
        return record

    async def get_by_id(self, wordlist_id: str) -> dict[str, Any] | None:
        return self._items.get(wordlist_id)

    async def get_by_key(self, app_id: str, list_key: str) -> dict[str, Any] | None:
        for item in self._items.values():
            if item["app_id"] == app_id and item["list_key"] == list_key:
                return item
        return None

    async def list_by_app(self, app_id: str) -> list[dict[str, Any]]:
        items = [i for i in self._items.values() if i["app_id"] == app_id]
        items.sort(key=lambda x: x.get("list_key", ""))
        return items

    async def update(
        self,
        wordlist_id: str,
        *,
        display_name: str | None = None,
        description: str | None = None,
        words: list[str] | None = None,
        enabled: bool | None = None,
    ) -> dict[str, Any] | None:
        item = self._items.get(wordlist_id)
        if not item:
            return None
        if display_name is not None:
            item["display_name"] = display_name
        if description is not None:
            item["description"] = description
        if words is not None:
            item["words"] = _normalize_words(words)
        if enabled is not None:
            item["enabled"] = enabled
        item["updated_at"] = datetime.now(timezone.utc).isoformat()
        return item

    async def delete(self, wordlist_id: str) -> bool:
        return self._items.pop(wordlist_id, None) is not None


_memory_store = MemoryWordlistStore()


def get_memory_wordlist_store() -> MemoryWordlistStore:
    return _memory_store


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE


class DatabaseWordlistStore(WordlistStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_dict(self, row) -> dict[str, Any]:
        from cgrc.models.wordlist import WordList

        assert isinstance(row, WordList)
        return {
            "id": row.id,
            "app_id": row.app_id,
            "list_key": row.list_key,
            "display_name": row.display_name,
            "description": row.description,
            "words": list(row.words_json or []),
            "enabled": row.enabled,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        }

    async def create(
        self,
        *,
        app_id: str,
        list_key: str,
        display_name: str,
        words: list[str],
        description: str | None = None,
        enabled: bool = True,
    ) -> dict[str, Any]:
        from cgrc.models.wordlist import WordList

        if await self.get_by_key(app_id, list_key):
            raise ValueError("wordlist key already exists")
        row = WordList(
            id=str(uuid.uuid4()),
            app_id=app_id,
            list_key=list_key,
            display_name=display_name,
            description=description,
            words_json=_normalize_words(words),
            enabled=enabled,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def get_by_id(self, wordlist_id: str) -> dict[str, Any] | None:
        from cgrc.models.wordlist import WordList

        row = await self._session.get(WordList, wordlist_id)
        return self._to_dict(row) if row else None

    async def get_by_key(self, app_id: str, list_key: str) -> dict[str, Any] | None:
        from cgrc.models.wordlist import WordList

        stmt = select(WordList).where(WordList.app_id == app_id, WordList.list_key == list_key)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return self._to_dict(row) if row else None

    async def list_by_app(self, app_id: str) -> list[dict[str, Any]]:
        from cgrc.models.wordlist import WordList

        stmt = select(WordList).where(WordList.app_id == app_id).order_by(WordList.list_key)
        result = await self._session.execute(stmt)
        return [self._to_dict(r) for r in result.scalars().all()]

    async def update(
        self,
        wordlist_id: str,
        *,
        display_name: str | None = None,
        description: str | None = None,
        words: list[str] | None = None,
        enabled: bool | None = None,
    ) -> dict[str, Any] | None:
        from cgrc.models.wordlist import WordList

        row = await self._session.get(WordList, wordlist_id)
        if not row:
            return None
        if display_name is not None:
            row.display_name = display_name
        if description is not None:
            row.description = description
        if words is not None:
            row.words_json = _normalize_words(words)
        if enabled is not None:
            row.enabled = enabled
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def delete(self, wordlist_id: str) -> bool:
        from cgrc.models.wordlist import WordList

        row = await self._session.get(WordList, wordlist_id)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.commit()
        return True
