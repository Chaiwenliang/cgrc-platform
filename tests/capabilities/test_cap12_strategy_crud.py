"""CAP-12 策略管理 CRUD — 验收测试"""

import asyncio
import uuid

import pytest

APP = "app_demo"


def _submit(text: str, user_id: str = "u1", biz_id: str | None = None):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": APP,
        "scene": "post",
        "biz_content_id": biz_id or str(uuid.uuid4()),
        "content": {"text": text, "images": [], "metadata": {}},
        "context": {"user_id": user_id},
    }


async def _wait_governance(client, content_id: str) -> dict:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        data = r.json()
        if data.get("governance_status") == "completed":
            return data
        await asyncio.sleep(0.02)
    return (await client.get(f"/v1/content/{content_id}/visibility")).json()


class TestCap12StrategyCrud:
    @pytest.mark.asyncio
    async def test_create_list_get_strategy(self, client):
        created = await client.post(
            "/v1/strategies",
            json={
                "app_id": APP,
                "domain": "content",
                "bundle": "default",
                "name": "custom-default",
                "config": {
                    "rules": [
                        {
                            "rule_id": "R-custom-block",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "blockedword"},
                            "action": "block",
                        }
                    ]
                },
            },
        )
        assert created.status_code == 200
        sid = created.json()["id"]
        assert created.json()["status"] == "draft"
        assert created.json()["version"] == 1

        listed = await client.get(f"/v1/strategies?app_id={APP}&domain=content")
        assert any(i["id"] == sid for i in listed.json()["items"])

        got = await client.get(f"/v1/strategies/{sid}")
        assert got.status_code == 200
        assert got.json()["name"] == "custom-default"

    @pytest.mark.asyncio
    async def test_activate_content_strategy_affects_governance(self, client):
        created = await client.post(
            "/v1/strategies",
            json={
                "app_id": APP,
                "domain": "content",
                "bundle": "default",
                "name": "block-blockedword",
                "config": {
                    "rules": [
                        {
                            "rule_id": "R-custom-block",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "blockedword"},
                            "action": "block",
                        }
                    ]
                },
            },
        )
        sid = created.json()["id"]
        activated = await client.post(f"/v1/strategies/{sid}/activate")
        assert activated.status_code == 200
        assert activated.json()["status"] == "active"

        resp = await client.post("/v1/content/submit", json=_submit("has blockedword inside", biz_id="cap12-block"))
        final = await _wait_governance(client, resp.json()["content_id"])
        assert final["governance_decision"] == "block"
        assert final["hit_rule_id"] == "R-custom-block"

    @pytest.mark.asyncio
    async def test_activate_routing_strategy(self, client):
        created = await client.post(
            "/v1/strategies",
            json={
                "app_id": APP,
                "domain": "routing",
                "bundle": "default",
                "name": "vip-to-strict",
                "config": {"tag_to_bundle": {"vip_user": "strict"}},
            },
        )
        sid = created.json()["id"]
        await client.post(f"/v1/strategies/{sid}/activate")
        await client.post(
            "/v1/user/u-vip/tags",
            json={"app_id": APP, "tag_code": "vip_user", "source": "manual"},
        )
        resp = await client.post("/v1/content/submit", json=_submit("hello world", user_id="u-vip", biz_id="cap12-vip"))
        final = await _wait_governance(client, resp.json()["content_id"])
        assert final["policy_bundle"] == "strict"
        assert final["governance_decision"] == "review"

    @pytest.mark.asyncio
    async def test_update_bumps_version(self, client):
        created = await client.post(
            "/v1/strategies",
            json={
                "app_id": APP,
                "domain": "content",
                "bundle": "default",
                "name": "v1",
                "config": {
                    "rules": [
                        {
                            "rule_id": "R1",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "x"},
                            "action": "block",
                        }
                    ]
                },
            },
        )
        sid = created.json()["id"]
        updated = await client.put(
            f"/v1/strategies/{sid}",
            json={
                "name": "v2",
                "config": {
                    "rules": [
                        {
                            "rule_id": "R2",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "y"},
                            "action": "block",
                        }
                    ]
                },
                "bump_version": True,
            },
        )
        assert updated.status_code == 200
        assert updated.json()["version"] == 2
        assert updated.json()["name"] == "v2"

    @pytest.mark.asyncio
    async def test_delete_draft_and_block_active_delete(self, client):
        created = await client.post(
            "/v1/strategies",
            json={
                "app_id": APP,
                "domain": "content",
                "bundle": "default",
                "name": "draft-delete",
                "config": {
                    "rules": [
                        {
                            "rule_id": "R1",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "z"},
                            "action": "block",
                        }
                    ]
                },
            },
        )
        sid = created.json()["id"]
        deleted = await client.delete(f"/v1/strategies/{sid}")
        assert deleted.status_code == 200

        active = await client.post(
            "/v1/strategies",
            json={
                "app_id": APP,
                "domain": "content",
                "bundle": "default",
                "name": "active-delete",
                "config": {
                    "rules": [
                        {
                            "rule_id": "R1",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "z"},
                            "action": "block",
                        }
                    ]
                },
            },
        )
        active_id = active.json()["id"]
        await client.post(f"/v1/strategies/{active_id}/activate")
        blocked = await client.delete(f"/v1/strategies/{active_id}")
        assert blocked.status_code == 409

    @pytest.mark.asyncio
    async def test_deactivate_restores_builtin_rules(self, client):
        created = await client.post(
            "/v1/strategies",
            json={
                "app_id": APP,
                "domain": "content",
                "bundle": "default",
                "name": "temp",
                "config": {
                    "rules": [
                        {
                            "rule_id": "R-only-custom",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "blockedword"},
                            "action": "block",
                        }
                    ]
                },
            },
        )
        sid = created.json()["id"]
        await client.post(f"/v1/strategies/{sid}/activate")
        deactivated = await client.post(f"/v1/strategies/{sid}/deactivate")
        assert deactivated.status_code == 200
        assert deactivated.json()["status"] == "draft"

        resp = await client.post("/v1/content/submit", json=_submit("buy spam now", biz_id="cap12-restore"))
        final = await _wait_governance(client, resp.json()["content_id"])
        assert final["hit_rule_id"] == "R-block-spam"

    @pytest.mark.asyncio
    async def test_reactivate_after_deactivate(self, client):
        created = await client.post(
            "/v1/strategies",
            json={
                "app_id": APP,
                "domain": "content",
                "bundle": "default",
                "name": "reactivate-me",
                "config": {
                    "rules": [
                        {
                            "rule_id": "R-reactivate",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "reactivate-word"},
                            "action": "block",
                        }
                    ]
                },
            },
        )
        sid = created.json()["id"]
        await client.post(f"/v1/strategies/{sid}/activate")
        deactivated = await client.post(f"/v1/strategies/{sid}/deactivate")
        assert deactivated.status_code == 200
        assert deactivated.json()["status"] == "draft"

        reactivated = await client.post(f"/v1/strategies/{sid}/activate")
        assert reactivated.status_code == 200
        assert reactivated.json()["status"] == "active"

        resp = await client.post(
            "/v1/content/submit",
            json=_submit("contains reactivate-word here", biz_id="cap12-reactivate"),
        )
        final = await _wait_governance(client, resp.json()["content_id"])
        assert final["governance_decision"] == "block"
        assert final["hit_rule_id"] == "R-reactivate"
