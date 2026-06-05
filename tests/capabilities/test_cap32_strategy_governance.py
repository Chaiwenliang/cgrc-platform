"""CAP-32 策略治理元数据：版本快照、归属目标、配置审计 — 验收测试"""

import pytest

APP = "app_demo"
ADMIN = "platform-admin"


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


class TestCap32StrategyGovernance:
    @pytest.mark.asyncio
    async def test_create_with_metadata_and_version_snapshot(self, client):
        created = await client.post(
            "/v1/strategies",
            headers=_hdr(),
            json={
                "app_id": APP,
                "domain": "content",
                "bundle": "default",
                "name": "cap32-meta",
                "owner_name": "策略负责人",
                "business_owner": "内容安全",
                "goal_summary": "降低违规曝光",
                "expected_effect": "block 命中率提升",
                "config": {
                    "rules": [
                        {
                            "rule_id": "R-cap32",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "cap32test"},
                            "action": "block",
                        }
                    ]
                },
            },
        )
        assert created.status_code == 200
        body = created.json()
        sid = body["id"]
        assert body["owner_name"] == "策略负责人"
        assert body["goal_summary"] == "降低违规曝光"
        assert body["version"] == 1

        versions = await client.get(f"/v1/strategies/{sid}/versions")
        assert versions.status_code == 200
        assert len(versions.json()["items"]) == 1
        assert versions.json()["items"][0]["version_no"] == 1

    @pytest.mark.asyncio
    async def test_config_update_bumps_version_and_logs_activity(self, client):
        created = await client.post(
            "/v1/strategies",
            headers=_hdr(),
            json={
                "app_id": APP,
                "domain": "content",
                "bundle": "strict",
                "name": "cap32-bump",
                "config": {
                    "rules": [
                        {
                            "rule_id": "R-cap32-b1",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "bump1"},
                            "action": "review",
                        }
                    ]
                },
            },
        )
        sid = created.json()["id"]
        updated = await client.put(
            f"/v1/strategies/{sid}",
            headers=_hdr(),
            json={
                "change_summary": "扩大送人审范围",
                "config": {
                    "rules": [
                        {
                            "rule_id": "R-cap32-b2",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "bump2"},
                            "action": "review",
                        }
                    ]
                },
            },
        )
        assert updated.status_code == 200
        assert updated.json()["version"] == 2

        versions = await client.get(f"/v1/strategies/{sid}/versions")
        assert len(versions.json()["items"]) == 2

        activity = await client.get(f"/v1/strategies/{sid}/activity")
        assert activity.status_code == 200
        actions = {i["action"] for i in activity.json()["items"]}
        assert "strategy.create" in actions
        assert "strategy.update" in actions

    @pytest.mark.asyncio
    async def test_seed_demo_strategies(self, client):
        await _bootstrap(client)
        r = await client.post(
            f"/v1/admin/strategies/seed-demo?app_id={APP}",
            headers=_hdr(),
        )
        assert r.status_code == 200
        first = r.json()["created"]
        assert first >= 1
        again = await client.post(
            f"/v1/admin/strategies/seed-demo?app_id={APP}",
            headers=_hdr(),
        )
        assert again.json()["created"] == 0
