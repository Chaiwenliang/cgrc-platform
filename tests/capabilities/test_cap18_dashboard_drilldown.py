"""CAP-18 看板下钻 — Webhook 投递 & 注册事件"""

import asyncio
import uuid

import pytest

APP = "app_demo"
SECRET = "test-secret-key"


async def _wait_webhooks(store, *, min_count: int = 1) -> None:
    for _ in range(50):
        if len(store.captured_events) >= min_count:
            return
        await asyncio.sleep(0.02)
    raise AssertionError("webhook not delivered")


class TestCap18DashboardDrilldown:
    @pytest.mark.asyncio
    async def test_webhook_drilldown_lists_deliveries(self, client):
        from cgrc.services.webhook_store import get_memory_webhook_store

        store = get_memory_webhook_store()
        await client.post(
            "/v1/webhooks/subscriptions",
            json={
                "app_id": APP,
                "url": "memory://cap18",
                "secret": SECRET,
                "events": ["content.governance_completed"],
            },
        )
        resp = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": "cap18-wh",
                "content": {"text": "hello cap18", "images": [], "metadata": {}},
                "context": {"user_id": "u1"},
            },
        )
        cid = resp.json()["content_id"]
        for _ in range(50):
            vis = await client.get(f"/v1/content/{cid}/visibility")
            if vis.json().get("governance_status") == "completed":
                break
            await asyncio.sleep(0.02)
        await _wait_webhooks(store)

        drill = await client.get(f"/v1/dashboard/webhooks?app_id={APP}")
        assert drill.status_code == 200
        body = drill.json()
        assert body["total"] >= 1
        assert any(i["event_type"] == "content.governance_completed" for i in body["items"])

        summary = await client.get(f"/v1/dashboard/summary?app_id={APP}")
        assert summary.json()["webhooks"]["total_deliveries"] >= 1

    @pytest.mark.asyncio
    async def test_registration_drilldown_with_decision(self, client):
        await client.post(
            "/v1/register/notify",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-cap18",
                "decision": "allow",
                "context": {"ip": "10.0.0.9", "channel": "ios"},
            },
        )
        drill = await client.get(f"/v1/dashboard/registrations?app_id={APP}")
        assert drill.status_code == 200
        body = drill.json()
        assert body["total"] >= 1
        assert body["items"][0]["decision"] == "allow"
        assert body["items"][0]["user_id"] == "u-cap18"
        assert body["by_decision"]["counts"].get("allow", 0) >= 1

        summary = await client.get(f"/v1/dashboard/summary?app_id={APP}")
        assert summary.json()["registration"]["total_events"] >= 1
        assert summary.json()["registration"]["by_decision"]["counts"].get("allow", 0) >= 1
