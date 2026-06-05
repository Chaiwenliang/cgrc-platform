"""Managed app (接入) persistence — CAP-15."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings
from cgrc.core.enums import AppIntegrationStatus
from cgrc.models.platform import ManagedApp
from cgrc.services.integration_spec import normalize_integration_config


class AppRegistryStore(ABC):
    @abstractmethod
    async def create(
        self,
        *,
        app_key: str,
        display_name: str,
        description: str | None = None,
        products: list[dict[str, Any]] | None = None,
        integration: dict[str, Any] | None = None,
        owner_reviewer_id: str | None = None,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def get_by_id(self, record_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def get_by_key(self, app_key: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def list_apps(self, *, status: str | None = None) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def update(
        self,
        record_id: str,
        *,
        display_name: str | None = None,
        description: str | None = None,
        status: str | None = None,
        products: list[dict[str, Any]] | None = None,
        integration: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def delete(self, record_id: str) -> bool:
        ...


class MemoryAppRegistryStore(AppRegistryStore):
    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}

    def clear(self) -> None:
        self._items.clear()

    async def create(
        self,
        *,
        app_key: str,
        display_name: str,
        description: str | None = None,
        products: list[dict[str, Any]] | None = None,
        integration: dict[str, Any] | None = None,
        owner_reviewer_id: str | None = None,
    ) -> dict[str, Any]:
        if await self.get_by_key(app_key):
            raise ValueError("app_key already exists")
        record_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        record = {
            "id": record_id,
            "app_key": app_key,
            "display_name": display_name,
            "description": description,
            "status": AppIntegrationStatus.ACTIVE.value,
            "products": products or [],
            "integration": normalize_integration_config(integration),
            "owner_reviewer_id": owner_reviewer_id,
            "created_at": now,
            "updated_at": now,
        }
        self._items[record_id] = record
        return record

    async def get_by_id(self, record_id: str) -> dict[str, Any] | None:
        return self._items.get(record_id)

    async def get_by_key(self, app_key: str) -> dict[str, Any] | None:
        for item in self._items.values():
            if item["app_key"] == app_key:
                return item
        return None

    async def list_apps(self, *, status: str | None = None) -> list[dict[str, Any]]:
        items = list(self._items.values())
        if status:
            items = [i for i in items if i["status"] == status]
        return sorted(items, key=lambda x: x["app_key"])

    async def update(
        self,
        record_id: str,
        *,
        display_name: str | None = None,
        description: str | None = None,
        status: str | None = None,
        products: list[dict[str, Any]] | None = None,
        integration: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        item = self._items.get(record_id)
        if not item:
            return None
        if display_name is not None:
            item["display_name"] = display_name
        if description is not None:
            item["description"] = description
        if status is not None:
            item["status"] = status
        if products is not None:
            item["products"] = products
        if integration is not None:
            item["integration"] = normalize_integration_config(integration)
        item["updated_at"] = datetime.now(timezone.utc)
        return item

    async def delete(self, record_id: str) -> bool:
        return self._items.pop(record_id, None) is not None


class DatabaseAppRegistryStore(AppRegistryStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_dict(self, row: ManagedApp) -> dict[str, Any]:
        return {
            "id": row.id,
            "app_key": row.app_key,
            "display_name": row.display_name,
            "description": row.description,
            "status": row.status,
            "products": list(row.products_json or []),
            "integration": normalize_integration_config(dict(row.integration_json or {})),
            "owner_reviewer_id": row.owner_reviewer_id,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }

    async def create(
        self,
        *,
        app_key: str,
        display_name: str,
        description: str | None = None,
        products: list[dict[str, Any]] | None = None,
        integration: dict[str, Any] | None = None,
        owner_reviewer_id: str | None = None,
    ) -> dict[str, Any]:
        if await self.get_by_key(app_key):
            raise ValueError("app_key already exists")
        record_id = str(uuid.uuid4())
        row = ManagedApp(
            id=record_id,
            app_key=app_key,
            display_name=display_name,
            description=description,
            status=AppIntegrationStatus.ACTIVE.value,
            products_json=products or [],
            integration_json=normalize_integration_config(integration),
            owner_reviewer_id=owner_reviewer_id,
        )
        self._session.add(row)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def get_by_id(self, record_id: str) -> dict[str, Any] | None:
        row = await self._session.get(ManagedApp, record_id)
        return self._to_dict(row) if row else None

    async def get_by_key(self, app_key: str) -> dict[str, Any] | None:
        stmt = select(ManagedApp).where(ManagedApp.app_key == app_key)
        result = await self._session.execute(stmt)
        row = result.scalar_one_or_none()
        return self._to_dict(row) if row else None

    async def list_apps(self, *, status: str | None = None) -> list[dict[str, Any]]:
        stmt = select(ManagedApp)
        if status:
            stmt = stmt.where(ManagedApp.status == status)
        stmt = stmt.order_by(ManagedApp.app_key)
        result = await self._session.execute(stmt)
        return [self._to_dict(r) for r in result.scalars().all()]

    async def update(
        self,
        record_id: str,
        *,
        display_name: str | None = None,
        description: str | None = None,
        status: str | None = None,
        products: list[dict[str, Any]] | None = None,
        integration: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        row = await self._session.get(ManagedApp, record_id)
        if not row:
            return None
        if display_name is not None:
            row.display_name = display_name
        if description is not None:
            row.description = description
        if status is not None:
            row.status = status
        if products is not None:
            row.products_json = products
        if integration is not None:
            row.integration_json = normalize_integration_config(integration)
        row.updated_at = datetime.now(timezone.utc)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def delete(self, record_id: str) -> bool:
        row = await self._session.get(ManagedApp, record_id)
        if not row:
            return False
        await self._session.delete(row)
        await self._session.commit()
        return True


_memory_app_registry = MemoryAppRegistryStore()


def get_memory_app_registry() -> MemoryAppRegistryStore:
    return _memory_app_registry


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE
