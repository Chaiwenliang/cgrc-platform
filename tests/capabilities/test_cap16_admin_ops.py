"""CAP-16 管理台增强 — 验收测试"""

import asyncio
import uuid

import pytest

APP = "app_demo"
ADMIN = "platform-admin"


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


def _hdr(reviewer_id: str = ADMIN) -> dict[str, str]:
    return {"X-Operator-Id": reviewer_id}


async def _wait_governance(client, content_id: str) -> None:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        if r.json().get("governance_status") == "completed":
            return
        await asyncio.sleep(0.02)


async def _wait_review_task(client, content_id: str) -> dict:
    for _ in range(50):
        r = await client.get(f"/v1/reviews?app_id={APP}&status=pending")
        items = [i for i in r.json()["items"] if i["content_id"] == content_id]
        if items:
            return items[0]
        await asyncio.sleep(0.02)
    raise AssertionError("review task not found")


class TestCap16AdminOps:
    @pytest.mark.asyncio
    async def test_integration_spec(self, client):
        resp = await client.get("/v1/admin/integration-spec")
        assert resp.status_code == 200
        body = resp.json()
        assert "content_apis" in body["spec"]
        assert body["default_config"]["api_base_url"]

    @pytest.mark.asyncio
    async def test_strategy_templates(self, client):
        resp = await client.get("/v1/strategies/templates")
        assert resp.status_code == 200
        keys = {t["template_key"] for t in resp.json()["items"]}
        assert "content_keyword_block" in keys
        assert len(resp.json()["disposal_actions"]) >= 3

    @pytest.mark.asyncio
    async def test_queue_seed_and_list(self, client):
        await _bootstrap(client)
        seed = await client.post("/v1/admin/queues/seed-demo?app_id=app_demo", headers=_hdr())
        assert seed.status_code == 200
        assert seed.json()["created"] >= 3
        listed = await client.get("/v1/admin/queues?app_id=app_demo&queue_kind=review", headers=_hdr())
        assert listed.status_code == 200
        assert len(listed.json()["items"]) >= 3

    @pytest.mark.asyncio
    async def test_queue_create_with_match_rules(self, client):
        await _bootstrap(client)
        created = await client.post(
            "/v1/admin/queues",
            headers=_hdr(),
            json={
                "app_id": APP,
                "queue_key": "review_cap16_custom",
                "display_name": "CAP16 自定义人审",
                "queue_kind": "review",
                "description": "测试完整匹配字段",
                "match_scenes": ["post"],
                "match_policy_bundles": ["default"],
                "match_statuses": ["pending", "in_progress"],
                "priority": 15,
                "enabled": True,
            },
        )
        assert created.status_code == 200, created.text
        body = created.json()
        assert body["match_scenes"] == ["post"]
        assert body["match_policy_bundles"] == ["default"]
        assert body["priority"] == 15

        updated = await client.put(
            f"/v1/admin/queues/{body['id']}",
            headers=_hdr(),
            json={"priority": 8, "enabled": False},
        )
        assert updated.status_code == 200
        assert updated.json()["priority"] == 8
        assert updated.json()["enabled"] is False

    @pytest.mark.asyncio
    async def test_audit_log_after_review_decide(self, client):
        await _bootstrap(client)
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": "cap16-audit",
                "content": {"text": "looks suspect to me", "images": [], "metadata": {}},
                "context": {"user_id": "u-audit"},
            },
        )
        content_id = submit.json()["content_id"]
        await _wait_governance(client, content_id)
        task = await _wait_review_task(client, content_id)
        await client.post(f"/v1/reviews/{task['id']}/claim", json={"reviewer_id": "reviewer-1"})
        await client.post(
            f"/v1/reviews/{task['id']}/decide",
            json={"reviewer_id": "reviewer-1", "decision": "approve", "note": "ok"},
        )
        logs = await client.get(f"/v1/admin/audit-logs?app_id={APP}&entity_type=content", headers=_hdr())
        assert logs.status_code == 200
        actions = {i["action"] for i in logs.json()["items"]}
        assert "review_decide" in actions

    @pytest.mark.asyncio
    async def test_dashboard_activity(self, client):
        await _bootstrap(client)
        resp = await client.get(f"/v1/dashboard/activity?app_id={APP}")
        assert resp.status_code == 200
        assert "items" in resp.json()

    @pytest.mark.asyncio
    async def test_reviewer_queue_keys_persist(self, client):
        await _bootstrap(client)
        await client.post(
            "/v1/admin/reviewers/batch",
            json={
                "items": [
                    {
                        "reviewer_id": "queue-reviewer",
                        "display_name": "队列审核员",
                        "role": "reviewer",
                        "app_ids": ["app_demo"],
                        "queue_keys": ["review_post_default", "appeal_penalty"],
                    }
                ],
                "replace_existing": True,
            },
            headers=_hdr(),
        )
        me = await client.get("/v1/admin/me", headers={"X-Operator-Id": "queue-reviewer"})
        assert me.status_code == 200
        assert set(me.json()["queue_keys"]) == {"review_post_default", "appeal_penalty"}

    @pytest.mark.asyncio
    async def test_app_integration_json_persist(self, client):
        await _bootstrap(client)
        create = await client.post(
            "/v1/admin/apps",
            headers=_hdr(),
            json={
                "app_key": "app_int",
                "display_name": "Integration App",
                "products": [{"product_key": "feed", "display_name": "Feed", "scenes": ["post"], "enabled": True}],
            },
        )
        assert create.status_code == 200
        app_id = create.json()["id"]
        assert create.json()["integration"]["api_base_url"]

        upd = await client.put(
            f"/v1/admin/apps/{app_id}",
            headers=_hdr(),
            json={
                "integration": {
                    "webhook_url": "https://example.com/hook",
                    "webhook_secret": "sec123",
                    "callback_events": ["content.governance_completed", "appeal.decided"],
                    "checklist_completed": ["app_id 与接入登记 app_key 一致"],
                }
            },
        )
        assert upd.status_code == 200
        assert upd.json()["integration"]["webhook_url"] == "https://example.com/hook"
        assert upd.json()["integration"]["webhook_secret"] == "sec123"

        get = await client.get(f"/v1/admin/apps/{app_id}", headers=_hdr())
        assert get.status_code == 200
        assert "appeal.decided" in get.json()["integration"]["callback_events"]

    @pytest.mark.asyncio
    async def test_content_drilldown_has_timestamps(self, client):
        await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": "cap16-ts",
                "content": {"text": "timestamp test", "images": [], "metadata": {}},
                "context": {"user_id": "u1"},
            },
        )
        resp = await client.get(f"/v1/dashboard/content?app_id={APP}")
        assert resp.status_code == 200
        if resp.json()["items"]:
            assert "created_at" in resp.json()["items"][0]
