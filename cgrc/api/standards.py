"""Governance standard wiki APIs — CAP-28."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field

from cgrc.core.enums import AdminPermission, StandardCategory, StandardDomain, StandardStatus, StandardVersionStatus
from cgrc.services.admin_permissions import has_permission
from cgrc.services.audit_service import record_operation
from cgrc.services.audit_log_service import search_audit_logs
from cgrc.services.standard_presets import DEMO_STANDARDS
from cgrc.services.standard_store import DatabaseStandardStore, StandardStore, get_memory_standard_store, use_database_backend
from cgrc.api.admin_ops import _get_reviewer_store, _require_operator, _resolve_operator

router = APIRouter()

_SCHEMA_RESTART_HINT = "数据库 schema 过旧，请执行 ./scripts/cursor-test-env.sh restart 后重试。"


def _http_from_schema_operational_error(exc: Exception) -> HTTPException | None:
    from sqlalchemy.exc import OperationalError

    if not isinstance(exc, OperationalError):
        return None
    msg = str(exc.orig) if getattr(exc, "orig", None) else str(exc)
    if "no such column" in msg.lower() or "successor_standard_key" in msg:
        return HTTPException(status_code=503, detail=_SCHEMA_RESTART_HINT)
    return None


class MeetingItem(BaseModel):
    id: str | None = None
    title: str
    held_at: str | None = None
    attendees: list[str] = Field(default_factory=list)
    minutes_link: str | None = None
    minutes_excerpt: str | None = None
    confirmed_by: str | None = None
    confirmed_at: str | None = None


class RequirementItem(BaseModel):
    id: str | None = None
    ref_code: str | None = None
    title: str
    description: str | None = None
    effect_metric: str | None = None
    effect_target: str | None = None
    effect_actual: str | None = None
    verification_method: str | None = None
    status: str = "draft"


class StandardCreateRequest(BaseModel):
    app_id: str
    standard_key: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=256)
    domain: StandardDomain = StandardDomain.GENERAL
    category: StandardCategory = StandardCategory.POLICY
    owner_id: str | None = None
    owner_name: str | None = None
    business_owner: str | None = None
    business_contacts: list[str] = Field(default_factory=list)
    policy_bundle: str | None = None
    successor_standard_key: str | None = None
    related_modules: list[str] = Field(default_factory=list)
    bound_queue_keys: list[str] = Field(default_factory=list)
    bound_scenes: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    next_review_date: str | None = None
    version_label: str = "v1.0"
    change_summary: str | None = None
    rule_content: str | None = None
    requirement_summary: str | None = None
    expected_effect: str | None = None
    effective_from: str | None = None
    meetings: list[MeetingItem] = Field(default_factory=list)
    requirements: list[RequirementItem] = Field(default_factory=list)


class StandardUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=256)
    domain: StandardDomain | None = None
    category: StandardCategory | None = None
    status: StandardStatus | None = None
    owner_id: str | None = None
    owner_name: str | None = None
    business_owner: str | None = None
    business_contacts: list[str] | None = None
    policy_bundle: str | None = None
    successor_standard_key: str | None = None
    related_modules: list[str] | None = None
    bound_queue_keys: list[str] | None = None
    bound_scenes: list[str] | None = None
    tags: list[str] | None = None
    next_review_date: str | None = None


class VersionUpdateRequest(BaseModel):
    version_label: str | None = None
    status: str | None = None
    change_summary: str | None = None
    rule_content: str | None = None
    requirement_summary: str | None = None
    expected_effect: str | None = None
    actual_effect_notes: str | None = None
    effective_from: str | None = None
    effective_to: str | None = None
    meetings: list[MeetingItem] | None = None
    requirements: list[RequirementItem] | None = None
    confirmed_by: str | None = None


class VersionCreateRequest(BaseModel):
    version_label: str | None = None
    change_summary: str | None = None
    rule_content: str | None = None
    requirement_summary: str | None = None
    expected_effect: str | None = None
    effective_from: str | None = None
    copy_from_version_no: int | None = None
    meetings: list[MeetingItem] | None = None
    requirements: list[RequirementItem] | None = None


class ActivateVersionRequest(BaseModel):
    effective_from: str | None = None


async def _get_standard_store() -> AsyncGenerator[StandardStore, None]:
    if use_database_backend():
        from cgrc.db.session import ensure_schema_patches, get_session_factory

        await ensure_schema_patches()
        factory = get_session_factory()
        async with factory() as session:
            yield DatabaseStandardStore(session)
    else:
        yield get_memory_standard_store()


def _require_view(operator: dict[str, Any]) -> None:
    if not (
        has_permission(operator, AdminPermission.VIEW_STANDARDS.value)
        or has_permission(operator, AdminPermission.MANAGE_STANDARDS.value)
    ):
        raise HTTPException(status_code=403, detail="view_standards permission required")


def _require_manage(operator: dict[str, Any]) -> None:
    if not has_permission(operator, AdminPermission.MANAGE_STANDARDS.value):
        raise HTTPException(status_code=403, detail="manage_standards permission required")


async def _audit_standard(
    *,
    app_id: str,
    standard_id: str,
    action: str,
    operator: dict[str, Any] | None,
    operator_id: str | None,
    summary: str,
    detail: dict[str, Any] | None = None,
) -> None:
    await record_operation(
        app_id=app_id,
        entity_type="governance_standard",
        entity_id=standard_id,
        action=action,
        operator_id=operator_id or operator.get("reviewer_id") if operator else "system",
        operator_name=operator.get("display_name") if operator else None,
        summary=summary,
        detail=detail,
    )


@router.get("/admin/standards")
async def list_standards(
    app_id: str = Query(...),
    q: str | None = Query(default=None),
    domain: str | None = Query(default=None),
    status: str | None = Query(default=None),
    business_owner: str | None = Query(default=None),
    owner_id: str | None = Query(default=None),
    tag: str | None = Query(default=None),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store=Depends(_get_reviewer_store),
    store: StandardStore = Depends(_get_standard_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    _require_view(operator)
    try:
        items = await store.list_standards(
            app_id=app_id,
            q=q,
            domain=domain,
            status=status,
            business_owner=business_owner,
            owner_id=owner_id,
            tag=tag,
        )
    except Exception as exc:
        http_exc = _http_from_schema_operational_error(exc)
        if http_exc:
            raise http_exc from exc
        raise
    return {"items": items, "total": len(items)}


@router.get("/admin/standards/review-due")
async def list_review_due_standards(
    app_id: str = Query(...),
    within_days: int = Query(default=30, ge=0, le=365),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store=Depends(_get_reviewer_store),
    store: StandardStore = Depends(_get_standard_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    _require_view(operator)
    try:
        items = await store.list_review_due(app_id=app_id, within_days=within_days)
    except Exception as exc:
        http_exc = _http_from_schema_operational_error(exc)
        if http_exc:
            raise http_exc from exc
        raise
    return {"items": items, "total": len(items), "within_days": within_days}


@router.get("/admin/standards/{standard_id}/activity")
async def list_standard_activity(
    standard_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store=Depends(_get_reviewer_store),
    store: StandardStore = Depends(_get_standard_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    _require_view(operator)
    record = await store.get_standard(standard_id)
    if not record:
        raise HTTPException(status_code=404, detail="standard not found")
    return await search_audit_logs(
        app_id=record["app_id"],
        entity_type="governance_standard",
        entity_id=standard_id,
        limit=limit,
        offset=offset,
    )


@router.get("/admin/standards/{standard_id}")
async def get_standard(
    standard_id: str,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store=Depends(_get_reviewer_store),
    store: StandardStore = Depends(_get_standard_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    _require_view(operator)
    record = await store.get_standard(standard_id)
    if not record:
        raise HTTPException(status_code=404, detail="standard not found")
    return record


@router.post("/admin/standards")
async def create_standard(
    body: StandardCreateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store=Depends(_get_reviewer_store),
    store: StandardStore = Depends(_get_standard_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    _require_manage(operator)
    try:
        record = await store.create_standard(
            app_id=body.app_id,
            standard_key=body.standard_key,
            title=body.title,
            domain=body.domain.value,
            category=body.category.value,
            owner_id=body.owner_id or x_operator_id,
            owner_name=body.owner_name,
            business_owner=body.business_owner,
            business_contacts=body.business_contacts,
            policy_bundle=body.policy_bundle,
            successor_standard_key=body.successor_standard_key,
            related_modules=body.related_modules,
            bound_queue_keys=body.bound_queue_keys,
            bound_scenes=body.bound_scenes,
            tags=body.tags,
            next_review_date=body.next_review_date,
            version_label=body.version_label,
            change_summary=body.change_summary,
            rule_content=body.rule_content,
            requirement_summary=body.requirement_summary,
            expected_effect=body.expected_effect,
            effective_from=body.effective_from,
            meetings=[m.model_dump() for m in body.meetings],
            requirements=[r.model_dump() for r in body.requirements],
            created_by=x_operator_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    await _audit_standard(
        app_id=body.app_id,
        standard_id=record["id"],
        action="standard_create",
        operator=operator,
        operator_id=x_operator_id,
        summary=f"创建标准「{record['title']}」",
        detail={"standard_key": record["standard_key"], "version_no": record.get("current_version_no")},
    )
    return record


@router.put("/admin/standards/{standard_id}")
async def update_standard(
    standard_id: str,
    body: StandardUpdateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store=Depends(_get_reviewer_store),
    store: StandardStore = Depends(_get_standard_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    _require_manage(operator)
    payload = body.model_dump(exclude_unset=True)
    if "domain" in payload and payload["domain"] is not None:
        payload["domain"] = payload["domain"].value if hasattr(payload["domain"], "value") else payload["domain"]
    if "category" in payload and payload["category"] is not None:
        payload["category"] = payload["category"].value if hasattr(payload["category"], "value") else payload["category"]
    if "status" in payload and payload["status"] is not None:
        payload["status"] = payload["status"].value if hasattr(payload["status"], "value") else payload["status"]
    record = await store.update_standard(standard_id, **payload)
    if not record:
        raise HTTPException(status_code=404, detail="standard not found")
    action = "standard_deprecate" if payload.get("status") == StandardStatus.DEPRECATED.value else "standard_update"
    summary = (
        f"废止标准「{record['title']}」"
        if action == "standard_deprecate"
        else f"更新标准「{record['title']}」"
    )
    await _audit_standard(
        app_id=record["app_id"],
        standard_id=standard_id,
        action=action,
        operator=operator,
        operator_id=x_operator_id,
        summary=summary,
        detail={"fields": list(payload.keys()), "status": record.get("status")},
    )
    return record


@router.post("/admin/standards/{standard_id}/versions")
async def create_version(
    standard_id: str,
    body: VersionCreateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store=Depends(_get_reviewer_store),
    store: StandardStore = Depends(_get_standard_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    _require_manage(operator)
    record = await store.create_version(
        standard_id,
        version_label=body.version_label,
        change_summary=body.change_summary,
        rule_content=body.rule_content,
        requirement_summary=body.requirement_summary,
        expected_effect=body.expected_effect,
        effective_from=body.effective_from,
        copy_from_version_no=body.copy_from_version_no,
        meetings=[m.model_dump() for m in body.meetings] if body.meetings is not None else None,
        requirements=[r.model_dump() for r in body.requirements] if body.requirements is not None else None,
        created_by=x_operator_id,
    )
    if not record:
        raise HTTPException(status_code=404, detail="standard not found")
    header = await store.get_standard(standard_id)
    await _audit_standard(
        app_id=header["app_id"] if header else "",
        standard_id=standard_id,
        action="standard_version_create",
        operator=operator,
        operator_id=x_operator_id,
        summary=f"新建版本 v{record['version_no']}",
        detail={"version_no": record["version_no"], "version_label": record.get("version_label")},
    )
    return record


@router.put("/admin/standards/{standard_id}/versions/{version_no}")
async def update_version(
    standard_id: str,
    version_no: int,
    body: VersionUpdateRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store=Depends(_get_reviewer_store),
    store: StandardStore = Depends(_get_standard_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    _require_manage(operator)
    payload = body.model_dump(exclude_unset=True)
    if payload.get("meetings") is not None:
        payload["meetings"] = [m if isinstance(m, dict) else m for m in payload["meetings"]]
    if payload.get("requirements") is not None:
        payload["requirements"] = [r if isinstance(r, dict) else r for r in payload["requirements"]]
    try:
        record = await store.update_version(standard_id, version_no, **payload)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    if not record:
        raise HTTPException(status_code=404, detail="version not found")
    header = await store.get_standard(standard_id)
    await _audit_standard(
        app_id=header["app_id"] if header else "",
        standard_id=standard_id,
        action="standard_version_update",
        operator=operator,
        operator_id=x_operator_id,
        summary=f"更新版本 v{version_no}",
        detail={"version_no": version_no, "fields": list(payload.keys())},
    )
    return record


@router.post("/admin/standards/{standard_id}/versions/{version_no}/activate")
async def activate_version(
    standard_id: str,
    version_no: int,
    body: ActivateVersionRequest,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store=Depends(_get_reviewer_store),
    store: StandardStore = Depends(_get_standard_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    _require_manage(operator)
    record = await store.activate_version(
        standard_id,
        version_no,
        effective_from=body.effective_from,
        approved_by=x_operator_id,
    )
    if not record:
        raise HTTPException(status_code=404, detail="standard or version not found")
    await _audit_standard(
        app_id=record["app_id"],
        standard_id=standard_id,
        action="standard_version_activate",
        operator=operator,
        operator_id=x_operator_id,
        summary=f"发布生效 v{version_no}",
        detail={
            "version_no": version_no,
            "effective_from": body.effective_from,
            "status": record.get("status"),
        },
    )
    return record


@router.post("/admin/standards/{standard_id}/versions/{version_no}/submit")
async def submit_version_for_confirm(
    standard_id: str,
    version_no: int,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store=Depends(_get_reviewer_store),
    store: StandardStore = Depends(_get_standard_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    _require_manage(operator)
    try:
        record = await store.submit_version_for_confirm(
            standard_id,
            version_no,
            submitted_by=x_operator_id,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    if not record:
        raise HTTPException(status_code=404, detail="standard or version not found")
    await _audit_standard(
        app_id=record["app_id"],
        standard_id=standard_id,
        action="standard_version_submit",
        operator=operator,
        operator_id=x_operator_id,
        summary=f"提交确认 v{version_no}",
        detail={"version_no": version_no, "status": record.get("status")},
    )
    return record


@router.delete("/admin/standards/{standard_id}")
async def delete_standard(
    standard_id: str,
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store=Depends(_get_reviewer_store),
    store: StandardStore = Depends(_get_standard_store),
):
    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    _require_manage(operator)
    record = await store.get_standard(standard_id)
    if not record:
        raise HTTPException(status_code=404, detail="standard not found")
    ok = await store.delete_standard(standard_id)
    if not ok:
        raise HTTPException(status_code=404, detail="standard not found")
    await _audit_standard(
        app_id=record["app_id"],
        standard_id=standard_id,
        action="standard_delete",
        operator=operator,
        operator_id=x_operator_id,
        summary=f"删除标准「{record['title']}」",
        detail={"standard_key": record.get("standard_key")},
    )
    return {"status": "deleted", "id": standard_id}


@router.post("/admin/standards/seed-demo")
async def seed_demo_standards(
    app_id: str = Query(...),
    repair: bool = Query(default=True, description="对已存在但未激活的演示标准尝试发布 v1"),
    x_operator_id: str | None = Header(default=None, alias="X-Operator-Id"),
    reviewer_store=Depends(_get_reviewer_store),
    store: StandardStore = Depends(_get_standard_store),
):
    from sqlalchemy.exc import OperationalError

    operator = _require_operator(await _resolve_operator(reviewer_store, x_operator_id))
    _require_manage(operator)
    created = 0
    activated = 0
    repaired = 0
    skipped = 0
    keys: list[str] = []
    errors: list[str] = []
    for raw in DEMO_STANDARDS:
        preset = dict(raw)
        auto_activate = preset.pop("auto_activate", False)
        key = str(preset["standard_key"])
        try:
            existing = await store.get_by_key(app_id, key)
            if existing:
                skipped += 1
                if repair:
                    binding_patch: dict[str, Any] = {}
                    preset_queues = list(preset.get("bound_queue_keys") or [])
                    preset_scenes = list(preset.get("bound_scenes") or [])
                    preset_bundle = str(preset.get("policy_bundle") or "").strip()
                    if preset_queues and not (existing.get("bound_queue_keys") or []):
                        binding_patch["bound_queue_keys"] = preset_queues
                    if preset_scenes and not (existing.get("bound_scenes") or []):
                        binding_patch["bound_scenes"] = preset_scenes
                    if preset_bundle and not str(existing.get("policy_bundle") or "").strip():
                        binding_patch["policy_bundle"] = preset_bundle
                    if binding_patch:
                        await store.update_standard(existing["id"], **binding_patch)
                        repaired += 1
                    if auto_activate and existing.get("status") != StandardStatus.ACTIVE.value:
                        full = await store.get_standard(existing["id"])
                        if full and full.get("versions"):
                            ver_no = full["versions"][0]["version_no"]
                            ver = full["versions"][0]
                            if ver.get("status") != StandardVersionStatus.ACTIVE.value:
                                await store.activate_version(
                                    existing["id"],
                                    ver_no,
                                    effective_from=preset.get("effective_from"),
                                    approved_by=x_operator_id,
                                )
                                repaired += 1
                                activated += 1
                continue
            record = await store.create_standard(app_id=app_id, created_by=x_operator_id, **preset)
            created += 1
            keys.append(key)
            if auto_activate and record.get("versions"):
                ver_no = record["versions"][0]["version_no"]
                await store.activate_version(
                    record["id"],
                    ver_no,
                    effective_from=preset.get("effective_from"),
                    approved_by=x_operator_id,
                )
                activated += 1
        except OperationalError as exc:
            msg = str(exc.orig) if getattr(exc, "orig", None) else str(exc)
            if "successor_standard_key" in msg or "no such column" in msg.lower():
                raise HTTPException(status_code=503, detail=_SCHEMA_RESTART_HINT) from exc
            errors.append(f"{key}: {msg}")
        except ValueError as exc:
            errors.append(f"{key}: {exc}")

    total = await store.list_standards(app_id=app_id)
    message = None
    if created == 0 and skipped > 0 and not repaired:
        message = f"演示标准已存在（共 {skipped} 条），列表应显示 {len(total)} 条。若仍为空请检查 App 与筛选条件。"
    elif created > 0:
        message = f"新建 {created} 条，发布生效 {activated} 条。"
    elif repaired > 0:
        message = f"已修复并发布 {repaired} 条历史演示标准。"

    if errors:
        raise HTTPException(status_code=500, detail="; ".join(errors))

    return {
        "app_id": app_id,
        "created": created,
        "skipped": skipped,
        "activated": activated,
        "repaired": repaired,
        "total": len(total),
        "standard_keys": keys,
        "message": message,
    }
