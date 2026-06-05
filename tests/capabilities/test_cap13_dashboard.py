"""CAP-13 数据看板 API — 验收测试"""

import asyncio
import uuid

import pytest

APP = "app_demo"


async def _wait_governance(client, content_id: str) -> None:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        if r.json().get("governance_status") == "completed":
            return
        await asyncio.sleep(0.02)


class TestCap13Dashboard:
    @pytest.mark.asyncio
    async def test_empty_dashboard_summary(self, client):
        resp = await client.get(f"/v1/dashboard/summary?app_id={APP}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["app_id"] == APP
        assert data["content"]["total"] == 0
        assert data["reviews"]["total"] == 0
        assert data["appeals"]["total"] == 0

    @pytest.mark.asyncio
    async def test_dashboard_reflects_content_and_reviews(self, client):
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": "cap13-dash",
                "content": {"text": "looks suspect to me", "images": [], "metadata": {}},
                "context": {"user_id": "u1"},
            },
        )
        cid = submit.json()["content_id"]
        await _wait_governance(client, cid)

        resp = await client.get(f"/v1/dashboard/summary?app_id={APP}")
        data = resp.json()
        assert data["content"]["total"] >= 1
        assert data["content"]["by_decision"]["counts"].get("review", 0) >= 1
        assert data["reviews"]["pending"] >= 1

    @pytest.mark.asyncio
    async def test_dashboard_reflects_penalties_and_appeals(self, client):
        apply_resp = await client.post(
            "/v1/user/u-dash/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        penalty_id = apply_resp.json()["id"]
        await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-dash",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "Please review this mute; I believe it was applied incorrectly.",
            },
        )

        resp = await client.get(f"/v1/dashboard/summary?app_id={APP}")
        data = resp.json()
        assert data["penalties"]["active"] >= 1
        assert data["penalties"]["by_action"].get("mute", 0) >= 1
        assert data["appeals"]["total"] >= 1
        assert data["appeals"]["pending_human"] >= 1

    @pytest.mark.asyncio
    async def test_dashboard_reflects_registration_events(self, client):
        await client.post(
            "/v1/register/notify",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-reg-dash",
                "decision": "allow",
                "context": {"ip": "10.0.0.8"},
            },
        )
        resp = await client.get(f"/v1/dashboard/summary?app_id={APP}")
        assert resp.json()["registration"]["total_events"] >= 1
