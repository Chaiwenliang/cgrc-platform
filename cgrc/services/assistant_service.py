"""Governance assistant orchestration — CAP-29 (read-only)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from cgrc.core.config import get_settings
from cgrc.core.enums import AdminPermission, ModelEndpointSlot
from cgrc.services.admin_permissions import assert_app_readable, has_permission
from cgrc.services.assistant_tools import TOOL_CATALOG, available_tools, gather_context
from cgrc.services.audit_log_store import get_memory_audit_log_store, use_database_backend
from cgrc.services.audit_service import record_operation
from cgrc.services.content_model_service import load_app_integration
from cgrc.services.model_endpoint_config import (
    _slot_settings,
    model_endpoints_from_integration,
    resolve_slot_config,
)

DISCLAIMER = "以上仅为分析与操作建议，请在管理台自行核对后执行；助手不会代您进行任何写操作。"

SYSTEM_PROMPT = """你是内容治理中台（CGRC）的运营咨询助手。
规则：
1. 仅根据提供的只读查询结果回答，不得编造未出现在数据中的数字或状态。
2. 不得声称已执行任何操作；不得输出可执行的 SQL/脚本/批量 API 调用。
3. 若用户要求修改配置、认领、裁定、启停策略等，只给出管理台操作步骤（页面路径与字段说明）。
4. 回答使用简体中文，结构：分析结论 → 建议操作步骤（编号列表）→ 简短免责说明。"""


def _format_content_trace_lines(data: dict[str, Any]) -> list[str]:
    """Summarize CAP-34 governance_resolution / timeline for offline assistant."""
    lines: list[str] = []
    c = data.get("content") or {}
    lines.append(
        f"- 内容 `{c.get('content_id')}` 决策={c.get('governance_decision')} "
        f"状态={c.get('governance_status')} 可见性={c.get('public_visibility')}"
    )
    resolution = c.get("governance_resolution")
    if isinstance(resolution, dict):
        name = resolution.get("strategy_name") or resolution.get("strategy_id") or "—"
        lines.append(f"- 生效策略：{name}（包 {resolution.get('bundle', '—')}）")
        matched = resolution.get("scope_matched")
        if matched is False:
            lines.append(f"- 策略范围未匹配：{resolution.get('scope_mismatch_reason') or '未知'}")
        elif matched is True:
            lines.append("- 策略范围：已匹配")
        if resolution.get("product_key"):
            lines.append(f"- 产品 product_key：{resolution['product_key']}")
        if resolution.get("review_queue_key"):
            lines.append(f"- 目标人审队列：{resolution['review_queue_key']}")
        if resolution.get("hit_rule_id"):
            lines.append(f"- 命中规则：{resolution['hit_rule_id']}")
        if resolution.get("disposition_action"):
            lines.append(f"- 规则动作：{resolution['disposition_action']}")

    for ev in data.get("timeline") or []:
        kind = ev.get("kind")
        if kind == "model":
            detail = ev.get("detail") if isinstance(ev.get("detail"), dict) else {}
            lines.append(
                f"- 模型节点：{ev.get('title')} "
                f"（slot={detail.get('slot', '—')}，建议={detail.get('recommendation', '—')}）"
            )
        elif kind == "appeal":
            detail = ev.get("detail") if isinstance(ev.get("detail"), dict) else {}
            qk = detail.get("queue_key")
            hints = detail.get("model_hints")
            if qk or hints:
                parts = []
                if qk:
                    parts.append(f"队列 {qk}")
                if isinstance(hints, dict) and hints.get("steps"):
                    parts.append(f"模型参考 {len(hints['steps'])} 步")
                lines.append(f"- 申诉事件：{ev.get('title')}（{', '.join(parts)}）")
    return lines


def _truncate_json(data: Any, max_len: int = 12000) -> str:
    text = json.dumps(data, ensure_ascii=False, default=str)
    if len(text) <= max_len:
        return text
    return text[: max_len - 20] + "…(已截断)"


def _offline_reply(message: str, contexts: list[dict[str, Any]], tools_used: list[str]) -> tuple[str, list[str]]:
    lines = [f"**分析结论**（离线汇总模式，已查询：{', '.join(tools_used) or '无'}）", ""]
    steps: list[str] = []

    for ctx in contexts:
        tool = ctx.get("tool")
        label = ctx.get("label", tool)
        data = ctx.get("data") or {}
        lines.append(f"### {label}")

        if tool == "dashboard_summary":
            content = data.get("content") or {}
            review = data.get("review") or {}
            appeal = data.get("appeal") or {}
            lines.append(
                f"- 内容总量 {content.get('total', 0)}；机审分布 {content.get('by_decision', {})}"
            )
            lines.append(
                f"- 人审待处理（含已认领待裁）{review.get('awaiting', 0)}；申诉待人工 {appeal.get('pending_human', 0)}"
            )
            if review.get("awaiting", 0) > 0:
                steps.append("打开「人审队列」查看待认领与已认领待裁任务并处理。")
            if appeal.get("pending_human", 0) > 0:
                steps.append("打开「申诉队列」按队列筛选待人工申诉。")

        elif tool == "content_search":
            items = data.get("items") or []
            lines.append(f"- 匹配 {data.get('total', len(items))} 条，展示前 {len(items)} 条")
            for it in items[:5]:
                lines.append(
                    f"  - `{it.get('content_id')}` 决策={it.get('governance_decision')} 可见性={it.get('public_visibility')}"
                )
            if items:
                steps.append("打开「内容明细」页，用内容 ID 或业务 ID 进一步筛选并查看链路。")

        elif tool == "content_trace":
            if data.get("error"):
                lines.append(f"- {data['error']}")
            else:
                lines.extend(_format_content_trace_lines(data))
                c = data.get("content") or {}
                cid = c.get("content_id")
                steps.append(f"在「内容明细」搜索 `{cid}` 查看「策略解析」面板与时间线。")
                resolution = c.get("governance_resolution")
                if isinstance(resolution, dict) and resolution.get("review_queue_key"):
                    steps.append(
                        f"到人审队列筛选 `{resolution['review_queue_key']}` 处理关联任务（若决策为 review）。"
                    )

        elif tool == "audit_search":
            items = data.get("items") or []
            lines.append(f"- 最近相关操作 {data.get('total', len(items))} 条")
            for it in items[:5]:
                lines.append(f"  - {it.get('created_at', '')} {it.get('action')} {it.get('summary') or ''}")
            steps.append("打开「操作日志」页使用相同关键词复核详情。")

        elif tool == "standards_search":
            items = data.get("items") or []
            lines.append(f"- 匹配标准 {data.get('total', len(items))} 条")
            for it in items[:5]:
                lines.append(f"  - [{it.get('standard_key')}] {it.get('title')} ({it.get('status')})")
            steps.append("打开「标准管理」查看版本与规则正文。")

        lines.append("")

    if not steps:
        steps = [
            "在顶部选择正确的「接入 App」后重试提问。",
            "涉及配置变更时，请到对应管理页（策略/队列/App 接入）由有权限同事操作。",
        ]

    if "改" in message or "启停" in message or "删除" in message or "认领" in message:
        steps.insert(0, "助手无写权限：请按下列步骤在管理台手动完成，执行前务必二次确认。")

    lines.append("**建议操作步骤**")
    for i, s in enumerate(steps, 1):
        lines.append(f"{i}. {s}")
    lines.append("")
    lines.append(f"*{DISCLAIMER}*")
    return "\n".join(lines), steps


def _assistant_llm_resolved(integration: dict[str, Any]) -> dict[str, Any] | None:
    app_cfg = model_endpoints_from_integration(integration).get(ModelEndpointSlot.ASSISTANT.value) or {}
    if not app_cfg.get("enabled"):
        return None
    resolved = resolve_slot_config(ModelEndpointSlot.ASSISTANT.value, integration=integration)
    if not (resolved.get("base_url") or "").strip():
        return None
    return resolved


async def _call_llm(message: str, contexts: list[dict[str, Any]], *, resolved: dict[str, Any]) -> str:
    slot = _slot_settings(ModelEndpointSlot.ASSISTANT.value)
    base_url = (resolved.get("base_url") or "").strip()
    if not base_url:
        raise RuntimeError("assistant base_url not configured")

    user_content = f"用户问题：{message}\n\n只读查询结果：\n{_truncate_json(contexts)}"
    payload = {
        "model": resolved.get("model") or slot.model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        "temperature": 0.2,
    }
    headers: dict[str, str] = {"Content-Type": "application/json"}
    if slot.api_key:
        headers["Authorization"] = f"Bearer {slot.api_key}"

    timeout = resolved.get("timeout_seconds") or slot.timeout_seconds
    url = base_url.rstrip("/") + "/v1/chat/completions"
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        body = resp.json()
    choices = body.get("choices") or []
    if not choices:
        raise RuntimeError("empty LLM response")
    return str(choices[0].get("message", {}).get("content") or "").strip()


async def _purge_old_assistant_logs(app_id: str) -> None:
    days = get_settings().assistant.retention_days
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    if use_database_backend():
        return
    store = get_memory_audit_log_store()
    kept: list[dict[str, Any]] = []
    for row in store._items:
        if row.get("entity_type") != "assistant_turn":
            kept.append(row)
            continue
        created = row.get("created_at")
        if not created:
            kept.append(row)
            continue
        try:
            ts = datetime.fromisoformat(created.replace("Z", "+00:00"))
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
        except ValueError:
            kept.append(row)
            continue
        if ts >= cutoff:
            kept.append(row)
    store._items.clear()
    store._items.extend(kept)


def _sources_from_contexts(contexts: list[dict[str, Any]]) -> list[dict[str, str]]:
    sources: list[dict[str, str]] = []
    for ctx in contexts:
        sources.append({"tool": ctx.get("tool", ""), "label": ctx.get("label", "")})
    return sources


async def assistant_chat(
    *,
    operator: dict[str, Any],
    app_id: str,
    message: str,
    session_id: str | None = None,
) -> dict[str, Any]:
    if not get_settings().assistant.enabled:
        raise PermissionError("assistant disabled")
    if not has_permission(operator, AdminPermission.USE_ASSISTANT.value):
        raise PermissionError("use_assistant permission required")
    assert_app_readable(operator, app_id)

    message = message.strip()
    if not message:
        raise ValueError("message required")
    if len(message) > 4000:
        raise ValueError("message too long (max 4000)")

    sid = session_id or str(uuid.uuid4())
    integration = await load_app_integration(app_id)
    contexts, tools_used = await gather_context(operator=operator, app_id=app_id, message=message)
    mode = "offline"
    suggested_steps: list[str] = []
    llm_resolved = _assistant_llm_resolved(integration)

    try:
        if llm_resolved:
            reply = await _call_llm(message, contexts, resolved=llm_resolved)
            if DISCLAIMER not in reply:
                reply = reply + f"\n\n*{DISCLAIMER}*"
            mode = "llm"
        else:
            reply, suggested_steps = _offline_reply(message, contexts, tools_used)
    except Exception:
        reply, suggested_steps = _offline_reply(message, contexts, tools_used)
        mode = "offline"

    await _purge_old_assistant_logs(app_id)
    await record_operation(
        app_id=app_id,
        entity_type="assistant_turn",
        entity_id=sid,
        action="assistant_chat",
        operator_id=operator.get("reviewer_id") or operator.get("id") or "unknown",
        operator_name=operator.get("display_name"),
        summary=message[:200],
        detail={
            "session_id": sid,
            "tools_used": tools_used,
            "mode": mode,
            "reply_preview": reply[:500],
            "available_tools": [t["key"] for t in available_tools(operator)],
        },
    )

    return {
        "session_id": sid,
        "reply": reply,
        "suggested_steps": suggested_steps,
        "sources": _sources_from_contexts(contexts),
        "tools_used": tools_used,
        "mode": mode,
        "disclaimer": DISCLAIMER,
        "available_tools": available_tools(operator),
    }


def assistant_capabilities(
    operator: dict[str, Any],
    *,
    integration: dict[str, Any] | None = None,
) -> dict[str, Any]:
    tools = available_tools(operator)
    perms = {t["permission"] for t in TOOL_CATALOG}
    llm_configured = False
    assistant_slot_mode = "off"
    if integration is not None:
        llm_resolved = _assistant_llm_resolved(integration)
        llm_configured = llm_resolved is not None
        app_cfg = model_endpoints_from_integration(integration).get(ModelEndpointSlot.ASSISTANT.value) or {}
        if app_cfg.get("enabled"):
            assistant_slot_mode = "platform" if app_cfg.get("use_platform_default", True) else "custom"
    return {
        "enabled": get_settings().assistant.enabled,
        "has_assistant_permission": has_permission(operator, AdminPermission.USE_ASSISTANT.value),
        "tools": tools,
        "read_permissions": [p for p in perms if has_permission(operator, p)],
        "llm_configured": llm_configured,
        "assistant_slot_mode": assistant_slot_mode,
        "retention_days": get_settings().assistant.retention_days,
        "disclaimer": DISCLAIMER,
    }
