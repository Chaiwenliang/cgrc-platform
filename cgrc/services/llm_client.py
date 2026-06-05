"""OpenAI-compatible LLM client for model slots — CAP-27/30."""

from __future__ import annotations

import json
from typing import Any

import httpx

from cgrc.core.config import get_settings
from cgrc.services.model_endpoint_config import _slot_settings


async def invoke_chat_completion(
    *,
    slot_key: str,
    resolved: dict[str, Any],
    system_prompt: str,
    user_prompt: str,
) -> tuple[dict[str, Any] | None, str]:
    """Returns (parsed_json_or_none, mode) where mode is llm | offline | skipped."""
    if not resolved.get("enabled"):
        return None, "skipped"
    if not resolved.get("configured") and not resolved.get("base_url"):
        return None, "offline"

    base_url = (resolved.get("base_url") or "").strip()
    if not base_url:
        return None, "offline"

    slot = _slot_settings(slot_key)
    payload = {
        "model": resolved.get("model") or slot.model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
    }
    headers: dict[str, str] = {"Content-Type": "application/json"}
    if slot.api_key:
        headers["Authorization"] = f"Bearer {slot.api_key}"

    timeout = resolved.get("timeout_seconds") or slot.timeout_seconds
    url = base_url.rstrip("/") + "/v1/chat/completions"
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            body = resp.json()
        choices = body.get("choices") or []
        if not choices:
            return None, "offline"
        text = str(choices[0].get("message", {}).get("content") or "").strip()
        return _parse_json_blob(text), "llm"
    except Exception:
        return None, "offline"


def _parse_json_blob(text: str) -> dict[str, Any] | None:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                return None
    return None
