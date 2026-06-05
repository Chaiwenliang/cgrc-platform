"""Governance standard wiki persistence — CAP-28."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import date, datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from cgrc.core.config import StorageBackend, get_settings
from cgrc.core.enums import StandardStatus, StandardVersionStatus
from cgrc.models.governance_standard import GovernanceStandard, GovernanceStandardVersion


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_date(value: str | date | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    return date.fromisoformat(text[:10])


def _ensure_meeting_ids(items: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw in items or []:
        row = dict(raw)
        if not row.get("id"):
            row["id"] = str(uuid.uuid4())
        out.append(row)
    return out


def _ensure_requirement_ids(items: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for raw in items or []:
        row = dict(raw)
        if not row.get("id"):
            row["id"] = str(uuid.uuid4())
        out.append(row)
    return out


class StandardStore(ABC):
    @abstractmethod
    async def create_standard(
        self,
        *,
        app_id: str,
        standard_key: str,
        title: str,
        domain: str,
        category: str,
        owner_id: str | None = None,
        owner_name: str | None = None,
        business_owner: str | None = None,
        business_contacts: list[str] | None = None,
        policy_bundle: str | None = None,
        related_modules: list[str] | None = None,
        tags: list[str] | None = None,
        next_review_date: str | date | None = None,
        version_label: str = "v1.0",
        change_summary: str | None = None,
        rule_content: str | None = None,
        requirement_summary: str | None = None,
        expected_effect: str | None = None,
        effective_from: str | date | None = None,
        meetings: list[dict[str, Any]] | None = None,
        requirements: list[dict[str, Any]] | None = None,
        created_by: str | None = None,
    ) -> dict[str, Any]:
        ...

    @abstractmethod
    async def list_standards(
        self,
        *,
        app_id: str,
        q: str | None = None,
        domain: str | None = None,
        status: str | None = None,
        business_owner: str | None = None,
        owner_id: str | None = None,
        tag: str | None = None,
    ) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def get_by_key(self, app_id: str, standard_key: str) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def get_standard(self, standard_id: str, *, with_versions: bool = True) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def update_standard(self, standard_id: str, **fields: Any) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def create_version(
        self,
        standard_id: str,
        *,
        version_label: str | None = None,
        change_summary: str | None = None,
        rule_content: str | None = None,
        requirement_summary: str | None = None,
        expected_effect: str | None = None,
        effective_from: str | date | None = None,
        meetings: list[dict[str, Any]] | None = None,
        requirements: list[dict[str, Any]] | None = None,
        created_by: str | None = None,
        copy_from_version_no: int | None = None,
    ) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def update_version(self, standard_id: str, version_no: int, **fields: Any) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def activate_version(
        self,
        standard_id: str,
        version_no: int,
        *,
        effective_from: str | date | None = None,
        approved_by: str | None = None,
    ) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def submit_version_for_confirm(
        self,
        standard_id: str,
        version_no: int,
        *,
        submitted_by: str | None = None,
    ) -> dict[str, Any] | None:
        ...

    @abstractmethod
    async def list_review_due(
        self,
        *,
        app_id: str,
        within_days: int = 30,
    ) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    async def delete_standard(self, standard_id: str) -> bool:
        ...


def _iso_date(value: Any) -> str | None:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        text = value.isoformat()
        return text[:10] if len(text) >= 10 and "T" not in text[:11] else text
    return str(value)


def _header_dict(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "app_id": row["app_id"],
        "standard_key": row["standard_key"],
        "title": row["title"],
        "domain": row["domain"],
        "category": row["category"],
        "status": row["status"],
        "owner_id": row.get("owner_id"),
        "owner_name": row.get("owner_name"),
        "business_owner": row.get("business_owner"),
        "business_contacts": row.get("business_contacts") or [],
        "policy_bundle": row.get("policy_bundle"),
        "successor_standard_key": row.get("successor_standard_key"),
        "related_modules": row.get("related_modules") or [],
        "bound_queue_keys": row.get("bound_queue_keys") or [],
        "bound_scenes": row.get("bound_scenes") or [],
        "tags": row.get("tags") or [],
        "next_review_date": _iso_date(row.get("next_review_date")),
        "current_version_no": row.get("current_version_no", 0),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def _version_dict(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "standard_id": row["standard_id"],
        "version_no": row["version_no"],
        "version_label": row["version_label"],
        "status": row["status"],
        "effective_from": _iso_date(row.get("effective_from")),
        "effective_to": _iso_date(row.get("effective_to")),
        "change_summary": row.get("change_summary"),
        "rule_content": row.get("rule_content"),
        "requirement_summary": row.get("requirement_summary"),
        "expected_effect": row.get("expected_effect"),
        "actual_effect_notes": row.get("actual_effect_notes"),
        "meetings": row.get("meetings") or [],
        "requirements": row.get("requirements") or [],
        "confirmed_by": row.get("confirmed_by"),
        "confirmed_at": row.get("confirmed_at"),
        "created_by": row.get("created_by"),
        "approved_by": row.get("approved_by"),
        "approved_at": row.get("approved_at"),
        "created_at": row.get("created_at"),
        "updated_at": row.get("updated_at"),
    }


def _matches_filters(
    header: dict[str, Any],
    *,
    q: str | None,
    domain: str | None,
    status: str | None,
    business_owner: str | None,
    owner_id: str | None,
    tag: str | None,
) -> bool:
    if domain and header.get("domain") != domain:
        return False
    if status and header.get("status") != status:
        return False
    if business_owner and business_owner not in (header.get("business_owner") or ""):
        return False
    if owner_id and header.get("owner_id") != owner_id:
        return False
    if tag and tag not in (header.get("tags") or []):
        return False
    if q:
        needle = q.lower()
        hay = " ".join(
            [
                header.get("standard_key") or "",
                header.get("title") or "",
                header.get("business_owner") or "",
                header.get("owner_name") or "",
                " ".join(header.get("tags") or []),
            ]
        ).lower()
        if needle not in hay:
            return False
    return True


class MemoryStandardStore(StandardStore):
    def __init__(self) -> None:
        self._headers: dict[str, dict[str, Any]] = {}
        self._versions: dict[str, dict[str, Any]] = {}

    def clear(self) -> None:
        self._headers.clear()
        self._versions.clear()

    async def _get_versions(self, standard_id: str) -> list[dict[str, Any]]:
        rows = [v for v in self._versions.values() if v["standard_id"] == standard_id]
        rows.sort(key=lambda x: x["version_no"])
        return [_version_dict(r) for r in rows]

    async def create_standard(self, **kwargs: Any) -> dict[str, Any]:
        app_id = kwargs["app_id"]
        standard_key = kwargs["standard_key"]
        for h in self._headers.values():
            if h["app_id"] == app_id and h["standard_key"] == standard_key:
                raise ValueError("standard key already exists")
        now = _now_iso()
        sid = str(uuid.uuid4())
        header = {
            "id": sid,
            "app_id": app_id,
            "standard_key": standard_key,
            "title": kwargs["title"],
            "domain": kwargs.get("domain") or "general",
            "category": kwargs.get("category") or "policy",
            "status": StandardStatus.DRAFT.value,
            "owner_id": kwargs.get("owner_id"),
            "owner_name": kwargs.get("owner_name"),
            "business_owner": kwargs.get("business_owner"),
            "business_contacts": list(kwargs.get("business_contacts") or []),
            "policy_bundle": kwargs.get("policy_bundle"),
            "successor_standard_key": kwargs.get("successor_standard_key"),
            "related_modules": list(kwargs.get("related_modules") or []),
            "bound_queue_keys": list(kwargs.get("bound_queue_keys") or []),
            "bound_scenes": list(kwargs.get("bound_scenes") or []),
            "tags": list(kwargs.get("tags") or []),
            "next_review_date": _parse_date(kwargs.get("next_review_date")),
            "current_version_no": 1,
            "created_at": now,
            "updated_at": now,
        }
        vid = str(uuid.uuid4())
        version = {
            "id": vid,
            "standard_id": sid,
            "version_no": 1,
            "version_label": kwargs.get("version_label") or "v1.0",
            "status": StandardVersionStatus.DRAFT.value,
            "effective_from": _parse_date(kwargs.get("effective_from")),
            "effective_to": None,
            "change_summary": kwargs.get("change_summary"),
            "rule_content": kwargs.get("rule_content"),
            "requirement_summary": kwargs.get("requirement_summary"),
            "expected_effect": kwargs.get("expected_effect"),
            "actual_effect_notes": None,
            "meetings": _ensure_meeting_ids(kwargs.get("meetings")),
            "requirements": _ensure_requirement_ids(kwargs.get("requirements")),
            "confirmed_by": None,
            "confirmed_at": None,
            "created_by": kwargs.get("created_by"),
            "approved_by": None,
            "approved_at": None,
            "created_at": now,
            "updated_at": now,
        }
        self._headers[sid] = header
        self._versions[vid] = version
        return {**_header_dict(header), "versions": [_version_dict(version)]}

    async def list_standards(self, **filters: Any) -> list[dict[str, Any]]:
        app_id = filters["app_id"]
        out: list[dict[str, Any]] = []
        for header in self._headers.values():
            if header["app_id"] != app_id:
                continue
            if not _matches_filters(header, **{k: filters.get(k) for k in ("q", "domain", "status", "business_owner", "owner_id", "tag")}):
                continue
            item = _header_dict(header)
            versions = await self._get_versions(header["id"])
            active = next((v for v in reversed(versions) if v["status"] == StandardVersionStatus.ACTIVE.value), None)
            item["active_version"] = active
            out.append(item)
        out.sort(key=lambda x: x.get("standard_key", ""))
        return out

    async def get_by_key(self, app_id: str, standard_key: str) -> dict[str, Any] | None:
        for header in self._headers.values():
            if header["app_id"] == app_id and header["standard_key"] == standard_key:
                return _header_dict(header)
        return None

    async def get_standard(self, standard_id: str, *, with_versions: bool = True) -> dict[str, Any] | None:
        header = self._headers.get(standard_id)
        if not header:
            return None
        item = _header_dict(header)
        if with_versions:
            item["versions"] = await self._get_versions(standard_id)
        return item

    async def update_standard(self, standard_id: str, **fields: Any) -> dict[str, Any] | None:
        header = self._headers.get(standard_id)
        if not header:
            return None
        for key in (
            "title",
            "domain",
            "category",
            "status",
            "owner_id",
            "owner_name",
            "business_owner",
            "policy_bundle",
            "successor_standard_key",
        ):
            if key in fields and fields[key] is not None:
                header[key] = fields[key]
        if "successor_standard_key" in fields and fields["successor_standard_key"] is None:
            header["successor_standard_key"] = None
        if "business_contacts" in fields and fields["business_contacts"] is not None:
            header["business_contacts"] = list(fields["business_contacts"])
        if "related_modules" in fields and fields["related_modules"] is not None:
            header["related_modules"] = list(fields["related_modules"])
        if "bound_queue_keys" in fields and fields["bound_queue_keys"] is not None:
            header["bound_queue_keys"] = list(fields["bound_queue_keys"])
        if "bound_scenes" in fields and fields["bound_scenes"] is not None:
            header["bound_scenes"] = list(fields["bound_scenes"])
        if "tags" in fields and fields["tags"] is not None:
            header["tags"] = list(fields["tags"])
        if "next_review_date" in fields:
            header["next_review_date"] = _parse_date(fields["next_review_date"])
        header["updated_at"] = _now_iso()
        return await self.get_standard(standard_id)

    async def create_version(self, standard_id: str, **kwargs: Any) -> dict[str, Any] | None:
        header = self._headers.get(standard_id)
        if not header:
            return None
        versions = await self._get_versions(standard_id)
        base = None
        if kwargs.get("copy_from_version_no"):
            base = next((v for v in versions if v["version_no"] == kwargs["copy_from_version_no"]), None)
        elif versions:
            base = versions[-1]
        next_no = (versions[-1]["version_no"] if versions else 0) + 1
        now = _now_iso()
        vid = str(uuid.uuid4())
        version = {
            "id": vid,
            "standard_id": standard_id,
            "version_no": next_no,
            "version_label": kwargs.get("version_label") or f"v{next_no}.0",
            "status": StandardVersionStatus.DRAFT.value,
            "effective_from": _parse_date(kwargs.get("effective_from")),
            "effective_to": None,
            "change_summary": kwargs.get("change_summary") or (base or {}).get("change_summary"),
            "rule_content": kwargs.get("rule_content") if kwargs.get("rule_content") is not None else (base or {}).get("rule_content"),
            "requirement_summary": kwargs.get("requirement_summary")
            if kwargs.get("requirement_summary") is not None
            else (base or {}).get("requirement_summary"),
            "expected_effect": kwargs.get("expected_effect")
            if kwargs.get("expected_effect") is not None
            else (base or {}).get("expected_effect"),
            "actual_effect_notes": None,
            "meetings": _ensure_meeting_ids(
                kwargs.get("meetings") if kwargs.get("meetings") is not None else (base or {}).get("meetings")
            ),
            "requirements": _ensure_requirement_ids(
                kwargs.get("requirements") if kwargs.get("requirements") is not None else (base or {}).get("requirements")
            ),
            "confirmed_by": None,
            "confirmed_at": None,
            "created_by": kwargs.get("created_by"),
            "approved_by": None,
            "approved_at": None,
            "created_at": now,
            "updated_at": now,
        }
        self._versions[vid] = version
        header["current_version_no"] = next_no
        header["updated_at"] = now
        return _version_dict(version)

    async def update_version(self, standard_id: str, version_no: int, **fields: Any) -> dict[str, Any] | None:
        version = next(
            (v for v in self._versions.values() if v["standard_id"] == standard_id and v["version_no"] == version_no),
            None,
        )
        if not version:
            return None
        if version["status"] == StandardVersionStatus.SUPERSEDED.value:
            raise ValueError("cannot edit superseded version")
        for key in (
            "version_label",
            "status",
            "change_summary",
            "rule_content",
            "requirement_summary",
            "expected_effect",
            "actual_effect_notes",
            "confirmed_by",
        ):
            if key in fields and fields[key] is not None:
                version[key] = fields[key]
        if "effective_from" in fields:
            version["effective_from"] = _parse_date(fields["effective_from"])
        if "effective_to" in fields:
            version["effective_to"] = _parse_date(fields["effective_to"])
        if "meetings" in fields and fields["meetings"] is not None:
            version["meetings"] = _ensure_meeting_ids(fields["meetings"])
        if "requirements" in fields and fields["requirements"] is not None:
            version["requirements"] = _ensure_requirement_ids(fields["requirements"])
        if fields.get("confirmed_at") is not None:
            version["confirmed_at"] = fields["confirmed_at"]
        version["updated_at"] = _now_iso()
        self._headers[standard_id]["updated_at"] = version["updated_at"]
        return _version_dict(version)

    async def activate_version(
        self,
        standard_id: str,
        version_no: int,
        *,
        effective_from: str | date | None = None,
        approved_by: str | None = None,
    ) -> dict[str, Any] | None:
        header = self._headers.get(standard_id)
        if not header:
            return None
        target = next(
            (v for v in self._versions.values() if v["standard_id"] == standard_id and v["version_no"] == version_no),
            None,
        )
        if not target:
            return None
        now = _now_iso()
        eff = _parse_date(effective_from) or target.get("effective_from") or date.today()
        for v in self._versions.values():
            if v["standard_id"] != standard_id:
                continue
            if v["version_no"] == version_no:
                v["status"] = StandardVersionStatus.ACTIVE.value
                v["effective_from"] = eff
                v["effective_to"] = None
                v["approved_by"] = approved_by
                v["approved_at"] = now
                v["updated_at"] = now
            elif v["status"] == StandardVersionStatus.ACTIVE.value:
                v["status"] = StandardVersionStatus.SUPERSEDED.value
                v["effective_to"] = eff
                v["updated_at"] = now
        header["status"] = StandardStatus.ACTIVE.value
        header["current_version_no"] = version_no
        header["updated_at"] = now
        return await self.get_standard(standard_id)

    async def submit_version_for_confirm(
        self,
        standard_id: str,
        version_no: int,
        *,
        submitted_by: str | None = None,
    ) -> dict[str, Any] | None:
        header = self._headers.get(standard_id)
        if not header:
            return None
        target = next(
            (v for v in self._versions.values() if v["standard_id"] == standard_id and v["version_no"] == version_no),
            None,
        )
        if not target:
            return None
        if target["status"] != StandardVersionStatus.DRAFT.value:
            raise ValueError("only draft version can be submitted for confirmation")
        now = _now_iso()
        target["status"] = StandardVersionStatus.PENDING_CONFIRM.value
        target["confirmed_by"] = submitted_by
        target["confirmed_at"] = now
        target["updated_at"] = now
        header["status"] = StandardStatus.PENDING_CONFIRM.value
        header["updated_at"] = now
        return await self.get_standard(standard_id)

    async def list_review_due(self, *, app_id: str, within_days: int = 30) -> list[dict[str, Any]]:
        today = date.today()
        horizon = today.fromordinal(today.toordinal() + max(within_days, 0))
        out: list[dict[str, Any]] = []
        for header in self._headers.values():
            if header["app_id"] != app_id:
                continue
            review_on = _parse_date(header.get("next_review_date"))
            if review_on is None or review_on > horizon:
                continue
            item = _header_dict(header)
            item["days_until_review"] = (review_on - today).days
            item["review_overdue"] = review_on < today
            out.append(item)
        out.sort(key=lambda x: (_parse_date(x.get("next_review_date")) or today, x.get("standard_key", "")))
        return out

    async def delete_standard(self, standard_id: str) -> bool:
        if standard_id not in self._headers:
            return False
        self._headers.pop(standard_id, None)
        to_drop = [vid for vid, v in self._versions.items() if v["standard_id"] == standard_id]
        for vid in to_drop:
            self._versions.pop(vid, None)
        return True


_memory_standard_store = MemoryStandardStore()


def get_memory_standard_store() -> MemoryStandardStore:
    return _memory_standard_store


def use_database_backend() -> bool:
    return get_settings().storage.backend == StorageBackend.DATABASE


def _orm_header(row: GovernanceStandard) -> dict[str, Any]:
    return {
        "id": row.id,
        "app_id": row.app_id,
        "standard_key": row.standard_key,
        "title": row.title,
        "domain": row.domain,
        "category": row.category,
        "status": row.status,
        "owner_id": row.owner_id,
        "owner_name": row.owner_name,
        "business_owner": row.business_owner,
        "business_contacts": row.business_contacts_json or [],
        "policy_bundle": row.policy_bundle,
        "successor_standard_key": row.successor_standard_key,
        "related_modules": row.related_modules_json or [],
        "bound_queue_keys": row.bound_queue_keys_json or [],
        "bound_scenes": row.bound_scenes_json or [],
        "tags": row.tags_json or [],
        "next_review_date": row.next_review_date.isoformat() if row.next_review_date else None,
        "current_version_no": row.current_version_no,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def _orm_version(row: GovernanceStandardVersion) -> dict[str, Any]:
    return {
        "id": row.id,
        "standard_id": row.standard_id,
        "version_no": row.version_no,
        "version_label": row.version_label,
        "status": row.status,
        "effective_from": row.effective_from.isoformat() if row.effective_from else None,
        "effective_to": row.effective_to.isoformat() if row.effective_to else None,
        "change_summary": row.change_summary,
        "rule_content": row.rule_content,
        "requirement_summary": row.requirement_summary,
        "expected_effect": row.expected_effect,
        "actual_effect_notes": row.actual_effect_notes,
        "meetings": row.meetings_json or [],
        "requirements": row.requirements_json or [],
        "confirmed_by": row.confirmed_by,
        "confirmed_at": row.confirmed_at.isoformat() if row.confirmed_at else None,
        "created_by": row.created_by,
        "approved_by": row.approved_by,
        "approved_at": row.approved_at.isoformat() if row.approved_at else None,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


class DatabaseStandardStore(StandardStore):
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_standard(self, **kwargs: Any) -> dict[str, Any]:
        sid = str(uuid.uuid4())
        vid = str(uuid.uuid4())
        header = GovernanceStandard(
            id=sid,
            app_id=kwargs["app_id"],
            standard_key=kwargs["standard_key"],
            title=kwargs["title"],
            domain=kwargs.get("domain") or "general",
            category=kwargs.get("category") or "policy",
            status=StandardStatus.DRAFT.value,
            owner_id=kwargs.get("owner_id"),
            owner_name=kwargs.get("owner_name"),
            business_owner=kwargs.get("business_owner"),
            business_contacts_json=list(kwargs.get("business_contacts") or []),
            policy_bundle=kwargs.get("policy_bundle"),
            successor_standard_key=kwargs.get("successor_standard_key"),
            related_modules_json=list(kwargs.get("related_modules") or []),
            bound_queue_keys_json=list(kwargs.get("bound_queue_keys") or []),
            bound_scenes_json=list(kwargs.get("bound_scenes") or []),
            tags_json=list(kwargs.get("tags") or []),
            next_review_date=_parse_date(kwargs.get("next_review_date")),
            current_version_no=1,
        )
        version = GovernanceStandardVersion(
            id=vid,
            standard_id=sid,
            version_no=1,
            version_label=kwargs.get("version_label") or "v1.0",
            status=StandardVersionStatus.DRAFT.value,
            effective_from=_parse_date(kwargs.get("effective_from")),
            change_summary=kwargs.get("change_summary"),
            rule_content=kwargs.get("rule_content"),
            requirement_summary=kwargs.get("requirement_summary"),
            expected_effect=kwargs.get("expected_effect"),
            meetings_json=_ensure_meeting_ids(kwargs.get("meetings")),
            requirements_json=_ensure_requirement_ids(kwargs.get("requirements")),
            created_by=kwargs.get("created_by"),
        )
        self._session.add(header)
        self._session.add(version)
        await self._session.commit()
        result = await self.get_standard(sid)
        assert result is not None
        return result

    async def list_standards(self, **filters: Any) -> list[dict[str, Any]]:
        stmt = select(GovernanceStandard).where(GovernanceStandard.app_id == filters["app_id"])
        if filters.get("domain"):
            stmt = stmt.where(GovernanceStandard.domain == filters["domain"])
        if filters.get("status"):
            stmt = stmt.where(GovernanceStandard.status == filters["status"])
        if filters.get("owner_id"):
            stmt = stmt.where(GovernanceStandard.owner_id == filters["owner_id"])
        if filters.get("business_owner"):
            stmt = stmt.where(GovernanceStandard.business_owner.contains(filters["business_owner"]))
        result = await self._session.execute(stmt.order_by(GovernanceStandard.standard_key))
        rows = result.scalars().all()
        out: list[dict[str, Any]] = []
        for row in rows:
            header = _orm_header(row)
            if not _matches_filters(
                header,
                q=filters.get("q"),
                domain=filters.get("domain"),
                status=filters.get("status"),
                business_owner=filters.get("business_owner"),
                owner_id=filters.get("owner_id"),
                tag=filters.get("tag"),
            ):
                continue
            ver_stmt = (
                select(GovernanceStandardVersion)
                .where(GovernanceStandardVersion.standard_id == row.id)
                .order_by(GovernanceStandardVersion.version_no.desc())
            )
            ver_result = await self._session.execute(ver_stmt)
            versions = [_orm_version(v) for v in ver_result.scalars().all()]
            active = next((v for v in versions if v["status"] == StandardVersionStatus.ACTIVE.value), None)
            item = _header_dict(header)
            item["active_version"] = active
            out.append(item)
        return out

    async def get_by_key(self, app_id: str, standard_key: str) -> dict[str, Any] | None:
        result = await self._session.execute(
            select(GovernanceStandard).where(
                GovernanceStandard.app_id == app_id,
                GovernanceStandard.standard_key == standard_key,
            )
        )
        row = result.scalar_one_or_none()
        return _header_dict(_orm_header(row)) if row else None

    async def get_standard(self, standard_id: str, *, with_versions: bool = True) -> dict[str, Any] | None:
        result = await self._session.execute(select(GovernanceStandard).where(GovernanceStandard.id == standard_id))
        row = result.scalar_one_or_none()
        if not row:
            return None
        item = _header_dict(_orm_header(row))
        if with_versions:
            ver_result = await self._session.execute(
                select(GovernanceStandardVersion)
                .where(GovernanceStandardVersion.standard_id == standard_id)
                .order_by(GovernanceStandardVersion.version_no)
            )
            item["versions"] = [_version_dict(_orm_version(v)) for v in ver_result.scalars().all()]
        return item

    async def update_standard(self, standard_id: str, **fields: Any) -> dict[str, Any] | None:
        result = await self._session.execute(select(GovernanceStandard).where(GovernanceStandard.id == standard_id))
        row = result.scalar_one_or_none()
        if not row:
            return None
        for key, attr in (
            ("title", "title"),
            ("domain", "domain"),
            ("category", "category"),
            ("status", "status"),
            ("owner_id", "owner_id"),
            ("owner_name", "owner_name"),
            ("business_owner", "business_owner"),
            ("policy_bundle", "policy_bundle"),
            ("successor_standard_key", "successor_standard_key"),
        ):
            if fields.get(key) is not None:
                setattr(row, attr, fields[key])
        if "successor_standard_key" in fields and fields["successor_standard_key"] is None:
            row.successor_standard_key = None
        if fields.get("business_contacts") is not None:
            row.business_contacts_json = list(fields["business_contacts"])
        if fields.get("related_modules") is not None:
            row.related_modules_json = list(fields["related_modules"])
        if fields.get("bound_queue_keys") is not None:
            row.bound_queue_keys_json = list(fields["bound_queue_keys"])
        if fields.get("bound_scenes") is not None:
            row.bound_scenes_json = list(fields["bound_scenes"])
        if fields.get("tags") is not None:
            row.tags_json = list(fields["tags"])
        if "next_review_date" in fields:
            row.next_review_date = _parse_date(fields["next_review_date"])
        row.updated_at = datetime.now(timezone.utc)
        await self._session.commit()
        return await self.get_standard(standard_id)

    async def create_version(self, standard_id: str, **kwargs: Any) -> dict[str, Any] | None:
        result = await self._session.execute(select(GovernanceStandard).where(GovernanceStandard.id == standard_id))
        header = result.scalar_one_or_none()
        if not header:
            return None
        ver_result = await self._session.execute(
            select(GovernanceStandardVersion)
            .where(GovernanceStandardVersion.standard_id == standard_id)
            .order_by(GovernanceStandardVersion.version_no.desc())
        )
        versions = ver_result.scalars().all()
        base = None
        if kwargs.get("copy_from_version_no"):
            base = next((v for v in versions if v.version_no == kwargs["copy_from_version_no"]), None)
        elif versions:
            base = versions[0]
        next_no = (versions[0].version_no if versions else 0) + 1
        version = GovernanceStandardVersion(
            id=str(uuid.uuid4()),
            standard_id=standard_id,
            version_no=next_no,
            version_label=kwargs.get("version_label") or f"v{next_no}.0",
            status=StandardVersionStatus.DRAFT.value,
            effective_from=_parse_date(kwargs.get("effective_from")),
            change_summary=kwargs.get("change_summary") or (base.change_summary if base else None),
            rule_content=kwargs.get("rule_content") if kwargs.get("rule_content") is not None else (base.rule_content if base else None),
            requirement_summary=kwargs.get("requirement_summary")
            if kwargs.get("requirement_summary") is not None
            else (base.requirement_summary if base else None),
            expected_effect=kwargs.get("expected_effect")
            if kwargs.get("expected_effect") is not None
            else (base.expected_effect if base else None),
            meetings_json=_ensure_meeting_ids(
                kwargs.get("meetings") if kwargs.get("meetings") is not None else (base.meetings_json if base else [])
            ),
            requirements_json=_ensure_requirement_ids(
                kwargs.get("requirements")
                if kwargs.get("requirements") is not None
                else (base.requirements_json if base else [])
            ),
            created_by=kwargs.get("created_by"),
        )
        header.current_version_no = next_no
        header.updated_at = datetime.now(timezone.utc)
        self._session.add(version)
        await self._session.commit()
        return _version_dict(_orm_version(version))

    async def update_version(self, standard_id: str, version_no: int, **fields: Any) -> dict[str, Any] | None:
        result = await self._session.execute(
            select(GovernanceStandardVersion).where(
                GovernanceStandardVersion.standard_id == standard_id,
                GovernanceStandardVersion.version_no == version_no,
            )
        )
        row = result.scalar_one_or_none()
        if not row:
            return None
        if row.status == StandardVersionStatus.SUPERSEDED.value:
            raise ValueError("cannot edit superseded version")
        for key, attr in (
            ("version_label", "version_label"),
            ("status", "status"),
            ("change_summary", "change_summary"),
            ("rule_content", "rule_content"),
            ("requirement_summary", "requirement_summary"),
            ("expected_effect", "expected_effect"),
            ("actual_effect_notes", "actual_effect_notes"),
            ("confirmed_by", "confirmed_by"),
        ):
            if fields.get(key) is not None:
                setattr(row, attr, fields[key])
        if "effective_from" in fields:
            row.effective_from = _parse_date(fields["effective_from"])
        if "effective_to" in fields:
            row.effective_to = _parse_date(fields["effective_to"])
        if fields.get("meetings") is not None:
            row.meetings_json = _ensure_meeting_ids(fields["meetings"])
        if fields.get("requirements") is not None:
            row.requirements_json = _ensure_requirement_ids(fields["requirements"])
        row.updated_at = datetime.now(timezone.utc)
        await self._session.commit()
        return _version_dict(_orm_version(row))

    async def activate_version(
        self,
        standard_id: str,
        version_no: int,
        *,
        effective_from: str | date | None = None,
        approved_by: str | None = None,
    ) -> dict[str, Any] | None:
        header_result = await self._session.execute(select(GovernanceStandard).where(GovernanceStandard.id == standard_id))
        header = header_result.scalar_one_or_none()
        if not header:
            return None
        ver_result = await self._session.execute(
            select(GovernanceStandardVersion).where(GovernanceStandardVersion.standard_id == standard_id)
        )
        versions = ver_result.scalars().all()
        target = next((v for v in versions if v.version_no == version_no), None)
        if not target:
            return None
        now = datetime.now(timezone.utc)
        eff = _parse_date(effective_from) or target.effective_from or date.today()
        for v in versions:
            if v.version_no == version_no:
                v.status = StandardVersionStatus.ACTIVE.value
                v.effective_from = eff
                v.effective_to = None
                v.approved_by = approved_by
                v.approved_at = now
                v.updated_at = now
            elif v.status == StandardVersionStatus.ACTIVE.value:
                v.status = StandardVersionStatus.SUPERSEDED.value
                v.effective_to = eff
                v.updated_at = now
        header.status = StandardStatus.ACTIVE.value
        header.current_version_no = version_no
        header.updated_at = now
        await self._session.commit()
        return await self.get_standard(standard_id)

    async def submit_version_for_confirm(
        self,
        standard_id: str,
        version_no: int,
        *,
        submitted_by: str | None = None,
    ) -> dict[str, Any] | None:
        header_result = await self._session.execute(select(GovernanceStandard).where(GovernanceStandard.id == standard_id))
        header = header_result.scalar_one_or_none()
        if not header:
            return None
        ver_result = await self._session.execute(
            select(GovernanceStandardVersion).where(
                GovernanceStandardVersion.standard_id == standard_id,
                GovernanceStandardVersion.version_no == version_no,
            )
        )
        target = ver_result.scalar_one_or_none()
        if not target:
            return None
        if target.status != StandardVersionStatus.DRAFT.value:
            raise ValueError("only draft version can be submitted for confirmation")
        now = datetime.now(timezone.utc)
        target.status = StandardVersionStatus.PENDING_CONFIRM.value
        target.confirmed_by = submitted_by
        target.confirmed_at = now
        target.updated_at = now
        header.status = StandardStatus.PENDING_CONFIRM.value
        header.updated_at = now
        await self._session.commit()
        return await self.get_standard(standard_id)

    async def list_review_due(self, *, app_id: str, within_days: int = 30) -> list[dict[str, Any]]:
        today = date.today()
        horizon = today.fromordinal(today.toordinal() + max(within_days, 0))
        result = await self._session.execute(select(GovernanceStandard).where(GovernanceStandard.app_id == app_id))
        out: list[dict[str, Any]] = []
        for row in result.scalars().all():
            review_on = row.next_review_date
            if review_on is None or review_on > horizon:
                continue
            item = _header_dict(_orm_header(row))
            item["days_until_review"] = (review_on - today).days
            item["review_overdue"] = review_on < today
            out.append(item)
        out.sort(key=lambda x: (_parse_date(x.get("next_review_date")) or today, x.get("standard_key", "")))
        return out

    async def delete_standard(self, standard_id: str) -> bool:
        result = await self._session.execute(select(GovernanceStandard).where(GovernanceStandard.id == standard_id))
        row = result.scalar_one_or_none()
        if not row:
            return False
        await self._session.delete(row)
        await self._session.commit()
        return True
