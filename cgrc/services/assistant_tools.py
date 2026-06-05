"""Read-only data tools for governance assistant — CAP-29."""

from __future__ import annotations

import re
from typing import Any

from cgrc.core.enums import AdminPermission
from cgrc.services.admin_permissions import has_permission
from cgrc.services.audit_log_service import search_audit_logs
from cgrc.services.dashboard_service import build_dashboard_summary, get_content_trace, list_content_drilldown
from cgrc.services.standard_store import get_memory_standard_store, use_database_backend

_UUID_RE = re.compile(
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",
    re.IGNORECASE,
)

TOOL_CATALOG: list[dict[str, str]] = [
    {"key": "dashboard_summary", "label": "业务看板概览", "permission": AdminPermission.VIEW_DASHBOARD.value},
    {"key": "content_search", "label": "内容检索", "permission": AdminPermission.VIEW_CONTENT.value},
    {"key": "content_trace", "label": "内容治理链路", "permission": AdminPermission.VIEW_CONTENT.value},
    {"key": "audit_search", "label": "操作日志", "permission": AdminPermission.VIEW_AUDIT_LOGS.value},
    {"key": "standards_search", "label": "治理标准", "permission": AdminPermission.VIEW_STANDARDS.value},
]

_INTENT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "dashboard_summary": ("看板", "指标", "概览", "dashboard", "统计"),
    "content_search": ("内容", "检索", "搜索", "content", "明细"),
    "content_trace": ("链路", "追溯", "trace", "治理过程", "机审", "策略解析", "model_hints", "人审队列"),
    "audit_search": ("审计", "日志", "操作记录", "audit", "谁操作"),
    "standards_search": ("标准", "wiki", "规范", "standard"),
}


def available_tools(operator: dict[str, Any]) -> list[dict[str, str]]:
    return [
        {"key": t["key"], "label": t["label"]}
        for t in TOOL_CATALOG
        if has_permission(operator, t["permission"])
    ]


def detect_tool_keys(message: str, operator: dict[str, Any]) -> list[str]:
    allowed = {t["key"] for t in available_tools(operator)}
    if not allowed:
        return []
    text = message.lower()
    hits: list[str] = []
    for key, words in _INTENT_KEYWORDS.items():
        if key not in allowed:
            continue
        if any(w in message or w.lower() in text for w in words):
            hits.append(key)
    if hits:
        return hits
    if "dashboard_summary" in allowed:
        return ["dashboard_summary"]
    return list(allowed)[:2]


def extract_content_id(message: str) -> str | None:
    match = _UUID_RE.search(message)
    return match.group(0) if match else None


def extract_search_query(message: str) -> str | None:
    for pat in (
        r"(?:搜索|查找|查询|检索)\s*[：:]\s*(.+)",
        r"(?:search|query)\s*[：:]\s*(.+)",
    ):
        m = re.search(pat, message, re.IGNORECASE)
        if m:
            return m.group(1).strip()[:128]
    return None


async def _list_standards(*, app_id: str, q: str | None) -> list[dict[str, Any]]:
    if use_database_backend():
        from cgrc.db.session import ensure_schema_patches, get_session_factory
        from cgrc.services.standard_store import DatabaseStandardStore

        await ensure_schema_patches()
        factory = get_session_factory()
        async with factory() as session:
            store = DatabaseStandardStore(session)
            return await store.list_standards(app_id=app_id, q=q)
    store = get_memory_standard_store()
    return await store.list_standards(app_id=app_id, q=q)


async def run_tool(
    tool_key: str,
    *,
    operator: dict[str, Any],
    app_id: str,
    message: str,
) -> dict[str, Any]:
    meta = next((t for t in TOOL_CATALOG if t["key"] == tool_key), None)
    if not meta or not has_permission(operator, meta["permission"]):
        raise PermissionError(f"tool not allowed: {tool_key}")

    if tool_key == "dashboard_summary":
        data = await build_dashboard_summary(app_id)
        return {"tool": tool_key, "label": meta["label"], "data": data}

    if tool_key == "content_search":
        q = extract_search_query(message)
        content_id = extract_content_id(message)
        data = await list_content_drilldown(
            app_id=app_id,
            q=q,
            content_id=content_id,
            limit=10,
            offset=0,
        )
        return {"tool": tool_key, "label": meta["label"], "data": data}

    if tool_key == "content_trace":
        content_id = extract_content_id(message)
        if not content_id:
            preview = await list_content_drilldown(app_id=app_id, limit=1, offset=0)
            items = preview.get("items") or []
            if not items:
                return {"tool": tool_key, "label": meta["label"], "data": {"error": "未找到内容，请在问题中提供 content_id（UUID）"}}
            content_id = items[0]["content_id"]
        try:
            data = await get_content_trace(app_id, content_id)
        except KeyError:
            data = {"error": f"content not found: {content_id}"}
        return {"tool": tool_key, "label": meta["label"], "data": data}

    if tool_key == "audit_search":
        q = extract_search_query(message) or message[:64]
        data = await search_audit_logs(app_id=app_id, q=q, limit=15, offset=0)
        return {"tool": tool_key, "label": meta["label"], "data": data}

    if tool_key == "standards_search":
        q = extract_search_query(message)
        items = await _list_standards(app_id=app_id, q=q)
        data = {"items": items[:15], "total": len(items)}
        return {"tool": tool_key, "label": meta["label"], "data": data}

    raise ValueError(f"unknown tool: {tool_key}")


async def gather_context(
    *,
    operator: dict[str, Any],
    app_id: str,
    message: str,
) -> tuple[list[dict[str, Any]], list[str]]:
    keys = detect_tool_keys(message, operator)
    contexts: list[dict[str, Any]] = []
    used: list[str] = []
    for key in keys:
        try:
            ctx = await run_tool(key, operator=operator, app_id=app_id, message=message)
            contexts.append(ctx)
            used.append(key)
        except (PermissionError, KeyError, ValueError):
            continue
    return contexts, used
