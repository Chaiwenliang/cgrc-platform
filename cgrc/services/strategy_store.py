"""Strategy policy persistence — CAP-12."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings
from cgrc.core.enums import StrategyStatus


class StrategyStore(ABC):
    @abstractmethod
    async def create(
        self,
        *,
        app_id: str,
        domain: str,
        bundle: str,
        name: str,
        config: dict[str, Any],
        description: str | None = None,
        owner_id: str | None = None,
        owner_name: str | None = None,
        business_owner: str | None = None,
        goal_summary: str | None = None,
        expected_effect: str | None = None,
        created_by: str | None = None,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def get_by_id(self, strategy_id: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def list_strategies(
        self,
        *,
        app_id: str | None = None,
        domain: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def update(
        self,
        strategy_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        owner_id: str | None = None,
        owner_name: str | None = None,
        business_owner: str | None = None,
        goal_summary: str | None = None,
        expected_effect: str | None = None,
        config: dict[str, Any] | None = None,
        bump_version: bool = False,
        change_summary: str | None = None,
        updated_by: str | None = None,
    ) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def list_versions(self, strategy_id: str) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def find_by_name(
        self, *, app_id: str, domain: str, bundle: str, name: str
    ) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def delete(self, strategy_id: str) -> bool:
        ...

    @abstractmethod
    async def set_status(self, strategy_id: str, status: StrategyStatus) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def deactivate_siblings(
        self,
        *,
        app_id: str,
        domain: str,
        bundle: str,
        except_id: str,
    ) -> None:
        ...


class MemoryStrategyStore(StrategyStore):
    def __init__(self) -> None:
        self._items: dict[str, dict[str, Any]] = {}
        self._versions: dict[str, list[dict[str, Any]]] = {}

    def clear(self) -> None:
        self._items.clear()
        self._versions.clear()

    async def _save_version(
        self,
        strategy_id: str,
        *,
        version_no: int,
        config: dict[str, Any],
        change_summary: str | None,
        created_by: str | None,
    ) -> None:
        versions = self._versions.setdefault(strategy_id, [])
        if any(v["version_no"] == version_no for v in versions):
            return
        versions.append(
            {
                "id": str(uuid.uuid4()),
                "strategy_id": strategy_id,
                "version_no": version_no,
                "change_summary": change_summary,
                "config_json": config,
                "created_by": created_by,
                "created_at": datetime.now(timezone.utc),
            }
        )
        versions.sort(key=lambda v: v["version_no"])

    async def create(
        self,
        *,
        app_id: str,
        domain: str,
        bundle: str,
        name: str,
        config: dict[str, Any],
        description: str | None = None,
        owner_id: str | None = None,
        owner_name: str | None = None,
        business_owner: str | None = None,
        goal_summary: str | None = None,
        expected_effect: str | None = None,
        created_by: str | None = None,
    ) -> dict[str, Any]:
        strategy_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)
        record = {
            "id": strategy_id,
            "app_id": app_id,
            "domain": domain,
            "bundle": bundle,
            "name": name,
            "description": description,
            "owner_id": owner_id,
            "owner_name": owner_name,
            "business_owner": business_owner,
            "goal_summary": goal_summary,
            "expected_effect": expected_effect,
            "version": 1,
            "status": StrategyStatus.DRAFT.value,
            "config_json": config,
            "created_at": now,
            "updated_at": now,
        }
        self._items[strategy_id] = record
        await self._save_version(
            strategy_id,
            version_no=1,
            config=config,
            change_summary="初始版本",
            created_by=created_by,
        )
        return record

    async def get_by_id(self, strategy_id: str) -> dict[str, Any] | None:
        return self._items.get(strategy_id)

    async def list_strategies(
        self,
        *,
        app_id: str | None = None,
        domain: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        items = list(self._items.values())
        if app_id:
            items = [i for i in items if i["app_id"] == app_id]
        if domain:
            items = [i for i in items if i["domain"] == domain]
        if status:
            items = [i for i in items if i["status"] == status]
        items.sort(key=lambda i: i["created_at"])
        return items

    async def update(
        self,
        strategy_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        owner_id: str | None = None,
        owner_name: str | None = None,
        business_owner: str | None = None,
        goal_summary: str | None = None,
        expected_effect: str | None = None,
        config: dict[str, Any] | None = None,
        bump_version: bool = False,
        change_summary: str | None = None,
        updated_by: str | None = None,
    ) -> dict[str, Any] | None:
        item = self._items.get(strategy_id)
        if not item:
            return None
        if name is not None:
            item["name"] = name
        if description is not None:
            item["description"] = description
        if owner_id is not None:
            item["owner_id"] = owner_id
        if owner_name is not None:
            item["owner_name"] = owner_name
        if business_owner is not None:
            item["business_owner"] = business_owner
        if goal_summary is not None:
            item["goal_summary"] = goal_summary
        if expected_effect is not None:
            item["expected_effect"] = expected_effect
        if config is not None:
            if bump_version:
                await self._save_version(
                    strategy_id,
                    version_no=item["version"],
                    config=item["config_json"],
                    change_summary=change_summary or "配置变更",
                    created_by=updated_by,
                )
                item["version"] = item["version"] + 1
            item["config_json"] = config
            if bump_version:
                await self._save_version(
                    strategy_id,
                    version_no=item["version"],
                    config=config,
                    change_summary=change_summary or "配置变更",
                    created_by=updated_by,
                )
        item["updated_at"] = datetime.now(timezone.utc)
        return item

    async def list_versions(self, strategy_id: str) -> list[dict[str, Any]]:
        return list(self._versions.get(strategy_id, []))

    async def find_by_name(
        self, *, app_id: str, domain: str, bundle: str, name: str
    ) -> dict[str, Any] | None:
        for item in self._items.values():
            if (
                item["app_id"] == app_id
                and item["domain"] == domain
                and item["bundle"] == bundle
                and item["name"] == name
            ):
                return item
        return None

    async def delete(self, strategy_id: str) -> bool:
        item = self._items.get(strategy_id)
        if not item or item["status"] == StrategyStatus.ACTIVE.value:
            return False
        del self._items[strategy_id]
        self._versions.pop(strategy_id, None)
        return True

    async def set_status(self, strategy_id: str, status: StrategyStatus) -> dict[str, Any] | None:
        item = self._items.get(strategy_id)
        if not item:
            return None
        item["status"] = status.value
        item["updated_at"] = datetime.now(timezone.utc)
        return item

    async def deactivate_siblings(
        self,
        *,
        app_id: str,
        domain: str,
        bundle: str,
        except_id: str,
    ) -> None:
        for item in self._items.values():
            if (
                item["id"] != except_id
                and item["app_id"] == app_id
                and item["domain"] == domain
                and item["bundle"] == bundle
                and item["status"] == StrategyStatus.ACTIVE.value
            ):
                item["status"] = StrategyStatus.DRAFT.value
                item["updated_at"] = datetime.now(timezone.utc)


class DatabaseStrategyStore(StrategyStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    def _to_dict(self, row) -> dict[str, Any]:
        from cgrc.models.strategy import StrategyPolicy

        assert isinstance(row, StrategyPolicy)
        return {
            "id": row.id,
            "app_id": row.app_id,
            "domain": row.domain,
            "bundle": row.bundle,
            "name": row.name,
            "description": row.description,
            "owner_id": row.owner_id,
            "owner_name": row.owner_name,
            "business_owner": row.business_owner,
            "goal_summary": row.goal_summary,
            "expected_effect": row.expected_effect,
            "version": row.version,
            "status": row.status,
            "config_json": row.config_json,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }

    def _version_to_dict(self, row) -> dict[str, Any]:
        from cgrc.models.strategy_version import StrategyPolicyVersion

        assert isinstance(row, StrategyPolicyVersion)
        return {
            "id": row.id,
            "strategy_id": row.strategy_id,
            "version_no": row.version_no,
            "change_summary": row.change_summary,
            "config_json": row.config_json,
            "created_by": row.created_by,
            "created_at": row.created_at,
        }

    async def _save_version(
        self,
        strategy_id: str,
        *,
        version_no: int,
        config: dict[str, Any],
        change_summary: str | None,
        created_by: str | None,
    ) -> None:
        from cgrc.models.strategy_version import StrategyPolicyVersion

        stmt = select(StrategyPolicyVersion).where(
            StrategyPolicyVersion.strategy_id == strategy_id,
            StrategyPolicyVersion.version_no == version_no,
        )
        result = await self._session.execute(stmt)
        if result.scalar_one_or_none():
            return
        self._session.add(
            StrategyPolicyVersion(
                id=str(uuid.uuid4()),
                strategy_id=strategy_id,
                version_no=version_no,
                change_summary=change_summary,
                config_json=config,
                created_by=created_by,
            )
        )

    async def create(
        self,
        *,
        app_id: str,
        domain: str,
        bundle: str,
        name: str,
        config: dict[str, Any],
        description: str | None = None,
        owner_id: str | None = None,
        owner_name: str | None = None,
        business_owner: str | None = None,
        goal_summary: str | None = None,
        expected_effect: str | None = None,
        created_by: str | None = None,
    ) -> dict[str, Any]:
        from cgrc.models.strategy import StrategyPolicy

        row = StrategyPolicy(
            id=str(uuid.uuid4()),
            app_id=app_id,
            domain=domain,
            bundle=bundle,
            name=name,
            description=description,
            owner_id=owner_id,
            owner_name=owner_name,
            business_owner=business_owner,
            goal_summary=goal_summary,
            expected_effect=expected_effect,
            config_json=config,
        )
        self._session.add(row)
        await self._save_version(
            row.id,
            version_no=1,
            config=config,
            change_summary="初始版本",
            created_by=created_by,
        )
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def get_by_id(self, strategy_id: str) -> dict[str, Any] | None:
        from cgrc.models.strategy import StrategyPolicy

        row = await self._session.get(StrategyPolicy, strategy_id)
        return self._to_dict(row) if row else None

    async def list_strategies(
        self,
        *,
        app_id: str | None = None,
        domain: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        from cgrc.models.strategy import StrategyPolicy

        stmt = select(StrategyPolicy).order_by(StrategyPolicy.created_at)
        if app_id:
            stmt = stmt.where(StrategyPolicy.app_id == app_id)
        if domain:
            stmt = stmt.where(StrategyPolicy.domain == domain)
        if status:
            stmt = stmt.where(StrategyPolicy.status == status)
        result = await self._session.execute(stmt)
        return [self._to_dict(r) for r in result.scalars().all()]

    async def update(
        self,
        strategy_id: str,
        *,
        name: str | None = None,
        description: str | None = None,
        owner_id: str | None = None,
        owner_name: str | None = None,
        business_owner: str | None = None,
        goal_summary: str | None = None,
        expected_effect: str | None = None,
        config: dict[str, Any] | None = None,
        bump_version: bool = False,
        change_summary: str | None = None,
        updated_by: str | None = None,
    ) -> dict[str, Any] | None:
        from cgrc.models.strategy import StrategyPolicy

        row = await self._session.get(StrategyPolicy, strategy_id)
        if not row:
            return None
        if name is not None:
            row.name = name
        if description is not None:
            row.description = description
        if owner_id is not None:
            row.owner_id = owner_id
        if owner_name is not None:
            row.owner_name = owner_name
        if business_owner is not None:
            row.business_owner = business_owner
        if goal_summary is not None:
            row.goal_summary = goal_summary
        if expected_effect is not None:
            row.expected_effect = expected_effect
        if config is not None:
            if bump_version:
                await self._save_version(
                    strategy_id,
                    version_no=row.version,
                    config=row.config_json,
                    change_summary=change_summary or "配置变更",
                    created_by=updated_by,
                )
                row.version += 1
            row.config_json = config
            if bump_version:
                await self._save_version(
                    strategy_id,
                    version_no=row.version,
                    config=config,
                    change_summary=change_summary or "配置变更",
                    created_by=updated_by,
                )
        row.updated_at = datetime.now(timezone.utc)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def list_versions(self, strategy_id: str) -> list[dict[str, Any]]:
        from cgrc.models.strategy_version import StrategyPolicyVersion

        stmt = (
            select(StrategyPolicyVersion)
            .where(StrategyPolicyVersion.strategy_id == strategy_id)
            .order_by(StrategyPolicyVersion.version_no)
        )
        result = await self._session.execute(stmt)
        return [self._version_to_dict(r) for r in result.scalars().all()]

    async def find_by_name(
        self, *, app_id: str, domain: str, bundle: str, name: str
    ) -> dict[str, Any] | None:
        from cgrc.models.strategy import StrategyPolicy

        stmt = select(StrategyPolicy).where(
            StrategyPolicy.app_id == app_id,
            StrategyPolicy.domain == domain,
            StrategyPolicy.bundle == bundle,
            StrategyPolicy.name == name,
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()
        return self._to_dict(row) if row else None

    async def delete(self, strategy_id: str) -> bool:
        from cgrc.models.strategy import StrategyPolicy
        from cgrc.models.strategy_version import StrategyPolicyVersion

        row = await self._session.get(StrategyPolicy, strategy_id)
        if not row or row.status == StrategyStatus.ACTIVE.value:
            return False
        versions = await self._session.execute(
            select(StrategyPolicyVersion).where(StrategyPolicyVersion.strategy_id == strategy_id)
        )
        for ver in versions.scalars().all():
            await self._session.delete(ver)
        await self._session.delete(row)
        await self._session.commit()
        return True

    async def set_status(self, strategy_id: str, status: StrategyStatus) -> dict[str, Any] | None:
        from cgrc.models.strategy import StrategyPolicy

        row = await self._session.get(StrategyPolicy, strategy_id)
        if not row:
            return None
        row.status = status.value
        row.updated_at = datetime.now(timezone.utc)
        await self._session.commit()
        await self._session.refresh(row)
        return self._to_dict(row)

    async def deactivate_siblings(
        self,
        *,
        app_id: str,
        domain: str,
        bundle: str,
        except_id: str,
    ) -> None:
        from cgrc.models.strategy import StrategyPolicy

        stmt = select(StrategyPolicy).where(
            StrategyPolicy.app_id == app_id,
            StrategyPolicy.domain == domain,
            StrategyPolicy.bundle == bundle,
            StrategyPolicy.status == StrategyStatus.ACTIVE.value,
            StrategyPolicy.id != except_id,
        )
        result = await self._session.execute(stmt)
        now = datetime.now(timezone.utc)
        for row in result.scalars().all():
            row.status = StrategyStatus.DRAFT.value
            row.updated_at = now
        await self._session.commit()


_memory_strategy_store = MemoryStrategyStore()


def get_memory_strategy_store() -> MemoryStrategyStore:
    return _memory_strategy_store


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE
