"""CAP-11 Webhook 通知 — 验收测试"""

import asyncio
import uuid

import pytest

APP = "app_demo"
SECRET = "test-secret-key"


async def _wait_webhooks(store, *, min_count: int = 1, timeout: float = 1.0) -> None:
    for _ in range(int(timeout / 0.02)):
        if len(store.captured_events) >= min_count:
            return
        await asyncio.sleep(0.02)
    raise AssertionError(f"expected at least {min_count} webhook events, got {len(store.captured_events)}")


async def _wait_delivery(client, *, app_id: str, status: str) -> dict:
    for _ in range(50):
        r = await client.get(f"/v1/webhooks/deliveries?app_id={app_id}&status={status}")
        items = r.json()["items"]
        if items:
            return items[-1]
        await asyncio.sleep(0.02)
    return (await client.get(f"/v1/webhooks/deliveries?app_id={app_id}&status={status}")).json()["items"][-1]


@pytest.fixture
async def webhook_client(client):
    from cgrc.services.webhook_store import get_memory_webhook_store

    store = get_memory_webhook_store()
    await client.post(
        "/v1/webhooks/subscriptions",
        json={
            "app_id": APP,
            "url": "memory://capture",
            "secret": SECRET,
            "events": [
                "content.governance_completed",
                "content.exposure_changed",
                "user.penalty_changed",
                "appeal.status_changed",
                "review.task_created",
            ],
        },
    )
    yield client, store
    store.captured_events.clear()


class TestCap11Webhooks:
    @pytest.mark.asyncio
    async def test_list_supported_events(self, client):
        resp = await client.get("/v1/webhooks/events")
        assert resp.status_code == 200
        assert "content.governance_completed" in resp.json()["events"]

    @pytest.mark.asyncio
    async def test_governance_completed_webhook(self, webhook_client):
        client, store = webhook_client
        resp = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": "cap11-gov",
                "content": {"text": "hello world", "images": [], "metadata": {}},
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
        event = next(e for e in store.captured_events if e["payload"]["event_type"] == "content.governance_completed")
        assert event["payload"]["data"]["content_id"] == cid
        assert "X-CGRC-Signature" in event["headers"]

        delivery = await _wait_delivery(client, app_id=APP, status="succeeded")
        assert delivery["event_type"] == "content.governance_completed"

    @pytest.mark.asyncio
    async def test_penalty_changed_webhook(self, webhook_client):
        client, store = webhook_client
        await client.post(
            "/v1/user/u-wh/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        await _wait_webhooks(store)
        event = store.captured_events[-1]
        assert event["payload"]["event_type"] == "user.penalty_changed"
        assert event["payload"]["data"]["action"] == "mute"

    @pytest.mark.asyncio
    async def test_exposure_changed_webhook(self, webhook_client):
        client, store = webhook_client
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": "cap11-exp",
                "content": {"text": "hello world", "images": [], "metadata": {}},
                "context": {"user_id": "u1"},
            },
        )
        cid = submit.json()["content_id"]
        for _ in range(50):
            vis = await client.get(f"/v1/content/{cid}/visibility")
            if vis.json().get("governance_status") == "completed":
                break
            await asyncio.sleep(0.02)
        store.captured_events.clear()

        await client.post(
            "/v1/metrics/report",
            json={"app_id": APP, "content_id": cid, "metrics": {"likes": 10, "reports": 0}},
        )
        await _wait_webhooks(store)
        assert store.captured_events[-1]["payload"]["event_type"] == "content.exposure_changed"
        assert store.captured_events[-1]["payload"]["data"]["exposure_tier"] == "L2_normal"

    @pytest.mark.asyncio
    async def test_review_task_created_webhook(self, webhook_client):
        client, store = webhook_client
        resp = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": "cap11-review",
                "content": {"text": "looks suspect to me", "images": [], "metadata": {}},
                "context": {"user_id": "u1"},
            },
        )
        cid = resp.json()["content_id"]
        for _ in range(50):
            vis = await client.get(f"/v1/content/{cid}/visibility")
            if vis.json().get("governance_status") == "completed":
                break
            await asyncio.sleep(0.02)

        await _wait_webhooks(store, min_count=2)
        types = {e["payload"]["event_type"] for e in store.captured_events}
        assert "content.governance_completed" in types
        assert "review.task_created" in types

    @pytest.mark.asyncio
    async def test_delete_subscription(self, client):
        created = await client.post(
            "/v1/webhooks/subscriptions",
            json={
                "app_id": APP,
                "url": "memory://capture",
                "secret": SECRET,
                "events": ["user.penalty_changed"],
            },
        )
        sub_id = created.json()["id"]
        deleted = await client.delete(f"/v1/webhooks/subscriptions/{sub_id}")
        assert deleted.status_code == 200
        listed = await client.get(f"/v1/webhooks/subscriptions?app_id={APP}")
        assert all(i["id"] != sub_id for i in listed.json()["items"])
