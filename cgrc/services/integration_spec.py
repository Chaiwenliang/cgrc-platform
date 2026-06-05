"""Default app integration API checklist — CAP-16."""

from __future__ import annotations

INTEGRATION_SPEC: dict[str, object] = {
    "version": "1.0",
    "title": "CGRC 业务接入规范",
    "required_headers": [
        {"name": "Content-Type", "value": "application/json", "required": True},
        {"name": "X-Request-Id", "description": "幂等/追踪，建议 UUID", "required": True},
    ],
    "content_apis": [
        {
            "method": "POST",
            "path": "/v1/content/submit",
            "required_fields": [
                "request_id",
                "app_id",
                "scene",
                "biz_content_id",
                "content.text",
                "context.user_id",
            ],
            "notes": "受理后返回 public_visibility / author_visibility / governance_status",
        },
        {
            "method": "POST",
            "path": "/v1/content/resubmit",
            "required_fields": ["request_id", "app_id", "scene", "biz_content_id", "content"],
        },
        {
            "method": "GET",
            "path": "/v1/content/{content_id}/visibility",
            "notes": "轮询治理结果，直至 governance_status=completed",
        },
        {
            "method": "POST",
            "path": "/v1/content/batch-visibility",
            "required_fields": ["app_id", "content_ids"],
        },
    ],
    "user_apis": [
        {"method": "GET", "path": "/v1/user/{user_id}/restrictions", "query": ["app_id"]},
        {"method": "GET", "path": "/v1/user/{user_id}/penalties", "query": ["app_id"]},
        {"method": "POST", "path": "/v1/user/{user_id}/penalties", "notes": "中台下发处罚"},
    ],
    "webhook": {
        "recommended_events": [
            "content.governance_completed",
            "penalty.issued",
            "penalty.revoked",
            "appeal.decided",
        ],
        "retry": "业务需幂等处理 delivery_id",
    },
    "data_quality": [
        "app_id 与接入登记 app_key 一致",
        "scene 必须在 App 产品配置 scenes 内",
        "biz_content_id 业务侧唯一，用于幂等",
        "user_id 稳定可关联风控画像",
    ],
}

DEFAULT_INTEGRATION_CONFIG: dict[str, object] = {
    "api_base_url": "http://127.0.0.1:8000",
    "webhook_url": "",
    "webhook_secret": "",
    "callback_events": ["content.governance_completed"],
    "checklist_completed": [],
    "appeal_machine_review": {
        "enabled": True,
        "auto_reject_confidence": 0.95,
        "min_reason_length": 5,
        "reject_keywords": ["frivolous"],
        "short_reason_route": "reject",
    },
    "model_endpoints": {},
    "operator_console": {
        "review_path": "/reviews",
        "appeal_path": "/appeals",
    },
}


def default_integration_config() -> dict[str, object]:
    return dict(DEFAULT_INTEGRATION_CONFIG)


def normalize_integration_config(raw: dict[str, object] | None) -> dict[str, object]:
    out = default_integration_config()
    if not raw:
        return out
    for key in ("api_base_url", "webhook_url", "webhook_secret"):
        if key in raw and raw[key] is not None:
            out[key] = raw[key]
    if isinstance(raw.get("callback_events"), list):
        out["callback_events"] = list(raw["callback_events"])
    if isinstance(raw.get("checklist_completed"), list):
        out["checklist_completed"] = list(raw["checklist_completed"])
    if isinstance(raw.get("appeal_machine_review"), dict):
        from cgrc.services.appeal_machine_config import appeal_machine_from_integration

        out["appeal_machine_review"] = appeal_machine_from_integration(raw)
    if isinstance(raw.get("model_endpoints"), dict):
        from cgrc.services.model_endpoint_config import normalize_model_endpoints

        out["model_endpoints"] = normalize_model_endpoints(raw["model_endpoints"])
    if isinstance(raw.get("operator_console"), dict):
        oc = raw["operator_console"]
        base_oc = dict(out.get("operator_console") or DEFAULT_INTEGRATION_CONFIG["operator_console"])
        for key in ("review_path", "appeal_path"):
            if key in oc and oc[key]:
                base_oc[key] = str(oc[key]).strip()
        out["operator_console"] = base_oc
    return out
