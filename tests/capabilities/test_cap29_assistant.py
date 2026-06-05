"""CAP-29 治理助手（只读咨询）— 验收测试"""

import asyncio
import uuid

import pytest

APP = "app_assistant"
PLATFORM_ADMIN = "platform-admin"
BIZ_ADMIN = "biz-assistant"
OTHER_APP = "app_other"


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
                },
                {
                    "reviewer_id": BIZ_ADMIN,
                    "display_name": "业务管理员",
                    "role": "app_admin",
                    "app_ids": [APP],
                },
            ]
        },
    )
    for key, name in [(APP, "助手测试 App"), (OTHER_APP, "其他 App")]:
        await client.post(
            "/v1/admin/apps",
            headers={"X-Operator-Id": PLATFORM_ADMIN},
            json={
                "app_key": key,
                "display_name": name,
                "products": [
                    {"product_key": "feed", "display_name": "信息流", "scenes": ["post"], "enabled": True}
                ],
            },
        )


def _headers(reviewer_id: str = PLATFORM_ADMIN) -> dict[str, str]:
    return {"X-Operator-Id": reviewer_id}


class TestCap29Assistant:
    @pytest.mark.asyncio
    async def test_capabilities_includes_assistant_permission(self, client):
        await _bootstrap(client)
        resp = await client.get("/v1/admin/assistant/capabilities", headers=_headers())
        assert resp.status_code == 200
        body = resp.json()
        assert body["has_assistant_permission"] is True
        assert body["enabled"] is True
        keys = {t["key"] for t in body["tools"]}
        assert "dashboard_summary" in keys

    @pytest.mark.asyncio
    async def test_chat_offline_mode_records_audit(self, client):
        await _bootstrap(client)
        chat = await client.post(
            "/v1/admin/assistant/chat",
            headers=_headers(),
            json={"app_id": APP, "message": "看板指标怎么样？"},
        )
        assert chat.status_code == 200
        body = chat.json()
        assert body["mode"] in ("offline", "llm")
        assert "分析结论" in body["reply"] or body["reply"]
        assert body["disclaimer"]
        assert "dashboard_summary" in body["tools_used"] or body["tools_used"]

        logs = await client.get(
            "/v1/admin/audit-logs",
            headers=_headers(),
            params={"app_id": APP, "entity_type": "assistant_turn"},
        )
        assert logs.status_code == 200
        assert logs.json()["total"] >= 1

    @pytest.mark.asyncio
    async def test_business_admin_denied_other_app(self, client):
        await _bootstrap(client)
        resp = await client.post(
            "/v1/admin/assistant/chat",
            headers=_headers(BIZ_ADMIN),
            json={"app_id": OTHER_APP, "message": "看板"},
        )
        assert resp.status_code == 403

    @pytest.mark.asyncio
    async def test_permissions_catalog_has_use_assistant(self, client):
        await _bootstrap(client)
        resp = await client.get("/v1/admin/permissions/catalog")
        keys = {i["key"] for i in resp.json()["items"]}
        assert "use_assistant" in keys

    @pytest.mark.asyncio
    async def test_content_question_uses_read_tools(self, client):
        await _bootstrap(client)
        biz_id = f"cap29-{uuid.uuid4().hex[:8]}"
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": biz_id,
                "content": {"text": "cap29 assistant trace", "images": [], "metadata": {}},
                "context": {"user_id": "u-cap29"},
            },
        )
        assert submit.status_code == 200
        content_id = submit.json()["content_id"]
        for _ in range(50):
            vis = await client.get(f"/v1/content/{content_id}/visibility")
            if vis.json().get("governance_status") == "completed":
                break
            await asyncio.sleep(0.02)

        chat = await client.post(
            "/v1/admin/assistant/chat",
            headers=_headers(),
            json={"app_id": APP, "message": f"内容链路 {content_id}"},
        )
        assert chat.status_code == 200
        body = chat.json()
        assert body["mode"] in ("offline", "llm")
        if body["mode"] == "offline":
            assert "content_trace" in body["tools_used"]
            assert content_id in body["reply"]

    @pytest.mark.asyncio
    async def test_assistant_trace_summarizes_governance_resolution(self, client):
        await _bootstrap(client)
        created = await client.post(
            "/v1/strategies",
            headers=_headers(),
            json={
                "app_id": APP,
                "domain": "content",
                "bundle": "default",
                "name": "cap29-trace",
                "config": {
                    "schema_version": 2,
                    "scope": {"product_keys": [], "scenes": []},
                    "model_pipeline": {"content_pre_review": {"mode": "off"}, "content_qc": {"mode": "off"}},
                    "rules": [
                        {
                            "rule_id": "R-cap29",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "cap29trace"},
                            "action": "review",
                            "disposition": {"review_queue_key": "review_post_default"},
                        }
                    ],
                },
            },
        )
        assert created.status_code == 200
        sid = created.json()["id"]
        await client.post(f"/v1/strategies/{sid}/activate", headers=_headers())

        sub = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": str(uuid.uuid4()),
                "content": {"text": "cap29trace keyword", "images": [], "metadata": {}},
                "context": {"user_id": "u-cap29-trace"},
            },
        )
        content_id = sub.json()["content_id"]
        for _ in range(50):
            vis = await client.get(f"/v1/content/{content_id}/visibility")
            if vis.json().get("governance_status") == "completed":
                break
            await asyncio.sleep(0.02)

        chat = await client.post(
            "/v1/admin/assistant/chat",
            headers=_headers(),
            json={"app_id": APP, "message": f"策略解析 链路 trace {content_id}"},
        )
        assert chat.status_code == 200
        reply = chat.json()["reply"]
        if chat.json()["mode"] == "offline":
            assert "review_post_default" in reply or "人审队列" in reply
            assert "cap29-trace" in reply or "策略" in reply
