"""CAP-06 用户标签与策略路由 — 验收测试"""

import asyncio
import uuid

import pytest

APP = "app_demo"


def _submit(user_id: str, text: str = "hello world"):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": APP,
        "scene": "post",
        "biz_content_id": str(uuid.uuid4()),
        "content": {"text": text, "images": [], "metadata": {}},
        "context": {"user_id": user_id},
    }


async def _wait_done(client, content_id: str) -> dict:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        data = r.json()
        if data.get("governance_status") == "completed":
            return data
        await asyncio.sleep(0.02)
    return (await client.get(f"/v1/content/{content_id}/visibility")).json()


class TestCap06TagRouting:
    @pytest.mark.asyncio
    async def test_new_user_default_bundle_passes(self, client):
        resp = await client.post("/v1/content/submit", json=_submit("u-normal"))
        final = await _wait_done(client, resp.json()["content_id"])
        assert final["policy_bundle"] == "default"
        assert final["governance_decision"] == "pass"

    @pytest.mark.asyncio
    async def test_high_risk_tag_uses_strict_bundle_review(self, client):
        await client.post(
            "/v1/user/u-risk/tags",
            json={"app_id": APP, "tag_code": "high_risk", "source": "manual"},
        )
        tags = await client.get(f"/v1/user/u-risk/tags?app_id={APP}")
        assert "high_risk" in tags.json()["tags"]

        resp = await client.post("/v1/content/submit", json=_submit("u-risk", "clean content"))
        final = await _wait_done(client, resp.json()["content_id"])
        assert final["policy_bundle"] == "strict"
        assert final["governance_decision"] == "review"
        assert final["hit_rule_id"] == "R-strict-auto-review"

    @pytest.mark.asyncio
    async def test_remove_tag_restores_default_pass(self, client):
        await client.post(
            "/v1/user/u-untag/tags",
            json={"app_id": APP, "tag_code": "high_risk"},
        )
        r1 = await client.post("/v1/content/submit", json=_submit("u-untag"))
        assert (await _wait_done(client, r1.json()["content_id"]))["governance_decision"] == "review"

        await client.delete(f"/v1/user/u-untag/tags/high_risk?app_id={APP}")
        r2 = await client.post("/v1/content/submit", json=_submit("u-untag"))
        final = await _wait_done(client, r2.json()["content_id"])
        assert final["policy_bundle"] == "default"
        assert final["governance_decision"] == "pass"

    @pytest.mark.asyncio
    async def test_strict_user_still_hits_spam_rule(self, client):
        await client.post(
            "/v1/user/u-spam/tags",
            json={"app_id": APP, "tag_code": "high_risk"},
        )
        resp = await client.post("/v1/content/submit", json=_submit("u-spam", "buy spam now"))
        final = await _wait_done(client, resp.json()["content_id"])
        assert final["governance_decision"] == "block"
        assert final["hit_rule_id"] == "R-block-spam"
