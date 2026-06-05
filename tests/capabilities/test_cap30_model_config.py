"""CAP-30 模型接口配置中心 — 验收测试"""

import pytest

APP = "app_models"
PLATFORM_ADMIN = "platform-admin"


async def _bootstrap(client):
    await client.post(
        "/v1/admin/reviewers/batch",
        json={
            "items": [
                {
                    "reviewer_id": PLATFORM_ADMIN,
                    "display_name": "平台管理员",
                    "role": "platform_admin",
                    "app_ids": [],
                }
            ]
        },
    )
    await client.post(
        "/v1/admin/apps",
        headers={"X-Operator-Id": PLATFORM_ADMIN},
        json={
            "app_key": APP,
            "display_name": "模型配置测试",
            "products": [
                {"product_key": "feed", "display_name": "信息流", "scenes": ["post"], "enabled": True}
            ],
        },
    )


def _headers() -> dict[str, str]:
    return {"X-Operator-Id": PLATFORM_ADMIN}


class TestCap30ModelConfig:
    @pytest.mark.asyncio
    async def test_catalog_four_slots(self, client):
        resp = await client.get("/v1/admin/model-config/catalog")
        assert resp.status_code == 200
        keys = {s["key"] for s in resp.json()["slots"]}
        assert keys == {
            "content_pre_review",
            "content_qc",
            "appeal_pre_review",
            "appeal_qc",
            "assistant",
        }

    @pytest.mark.asyncio
    async def test_platform_defaults_and_app_override(self, client):
        await _bootstrap(client)
        plat = await client.get("/v1/admin/model-config/platform-defaults", headers=_headers())
        assert plat.status_code == 200
        assert "content_pre_review" in plat.json()["defaults"]

        put = await client.put(
            f"/v1/admin/model-config?app_id={APP}",
            headers=_headers(),
            json={
                "content_pre_review": {
                    "enabled": True,
                    "use_platform_default": False,
                    "base_url": "http://llm.internal/v1",
                    "model": "pre-review-v1",
                }
            },
        )
        assert put.status_code == 200
        resolved = put.json()["resolved"]["content_pre_review"]
        assert resolved["enabled"] is True
        assert resolved["base_url"] == "http://llm.internal/v1"
        assert resolved["source"] == "app"

        get = await client.get(f"/v1/admin/model-config?app_id={APP}", headers=_headers())
        assert get.status_code == 200
        assert get.json()["resolved"]["content_pre_review"]["configured"] is True

    @pytest.mark.asyncio
    async def test_assistant_slot_app_override(self, client):
        await _bootstrap(client)
        put = await client.put(
            f"/v1/admin/model-config?app_id={APP}",
            headers=_headers(),
            json={
                "assistant": {
                    "enabled": True,
                    "use_platform_default": False,
                    "base_url": "http://llm.internal/v1",
                    "model": "assistant-v1",
                }
            },
        )
        assert put.status_code == 200
        body = put.json()
        assert "platform_defaults" in body
        assert "assistant" in body["platform_defaults"]
        resolved = body["resolved"]["assistant"]
        assert resolved["enabled"] is True
        assert resolved["base_url"] == "http://llm.internal/v1"
        assert resolved["source"] == "app"

    @pytest.mark.asyncio
    async def test_integration_normalize_includes_model_endpoints(self, client):
        await _bootstrap(client)
        listed = await client.get("/v1/admin/apps", headers=_headers())
        app = next(i for i in listed.json()["items"] if i["app_key"] == APP)
        assert "model_endpoints" in app["integration"]
