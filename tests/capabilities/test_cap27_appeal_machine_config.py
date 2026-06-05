"""CAP-27 申诉机审按 App 可配置 — 验收测试"""

import uuid

import pytest

APP = "app_appeal_cfg"
ADMIN = "platform-admin"
SAMPLE_PRODUCTS = [
    {"product_key": "feed", "display_name": "信息流", "scenes": ["post"], "enabled": True},
]


def _hdr() -> dict[str, str]:
    return {"X-Operator-Id": ADMIN}


async def _bootstrap(client):
    await client.post(
        "/v1/admin/reviewers/batch",
        json={
            "items": [
                {
                    "reviewer_id": ADMIN,
                    "display_name": "平台管理员",
                    "role": "platform_admin",
                    "app_ids": [],
                }
            ]
        },
    )


class TestCap27AppealMachineConfig:
    @pytest.mark.asyncio
    async def test_disabled_routes_all_to_human(self, client):
        await _bootstrap(client)
        created = await client.post(
            "/v1/admin/apps",
            headers=_hdr(),
            json={
                "app_key": APP,
                "display_name": "申诉配置测试",
                "products": SAMPLE_PRODUCTS,
                "integration": {
                    "appeal_machine_review": {
                        "enabled": False,
                        "auto_reject_confidence": 0.5,
                    }
                },
            },
        )
        assert created.status_code == 200

        apply_resp = await client.post(
            "/v1/user/u-cap27-off/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        penalty_id = apply_resp.json()["id"]

        appeal = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-cap27-off",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "bad",
            },
        )
        assert appeal.status_code == 200
        assert appeal.json()["status"] == "pending_human"
        assert appeal.json()["machine_route"] != "auto_reject"

    @pytest.mark.asyncio
    async def test_short_reason_human_route(self, client):
        await _bootstrap(client)
        created = await client.post(
            "/v1/admin/apps",
            headers=_hdr(),
            json={
                "app_key": f"{APP}_human",
                "display_name": "过短转人工",
                "products": SAMPLE_PRODUCTS,
                "integration": {
                    "appeal_machine_review": {
                        "enabled": True,
                        "min_reason_length": 20,
                        "short_reason_route": "human",
                        "auto_reject_confidence": 0.95,
                    }
                },
            },
        )
        assert created.status_code == 200
        app_key = f"{APP}_human"

        apply_resp = await client.post(
            "/v1/user/u-cap27-h/penalties",
            json={"app_id": app_key, "action": "mute", "reason_code": "spam"},
        )
        penalty_id = apply_resp.json()["id"]

        appeal = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": app_key,
                "user_id": "u-cap27-h",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "too short",
            },
        )
        assert appeal.status_code == 200
        assert appeal.json()["status"] == "pending_human"

    @pytest.mark.asyncio
    async def test_default_short_reason_auto_reject(self, client):
        await _bootstrap(client)
        await client.post(
            "/v1/admin/apps",
            headers=_hdr(),
            json={
                "app_key": f"{APP}_default",
                "display_name": "默认机审",
                "products": SAMPLE_PRODUCTS,
            },
        )
        app_key = f"{APP}_default"

        apply_resp = await client.post(
            "/v1/user/u-cap27-def/penalties",
            json={"app_id": app_key, "action": "mute", "reason_code": "spam"},
        )
        penalty_id = apply_resp.json()["id"]

        appeal = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": app_key,
                "user_id": "u-cap27-def",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "bad",
            },
        )
        assert appeal.status_code == 200
        assert appeal.json()["status"] == "rejected"
        assert appeal.json()["machine_route"] == "auto_reject"
