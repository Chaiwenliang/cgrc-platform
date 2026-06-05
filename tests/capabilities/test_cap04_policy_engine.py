"""CAP-04 规则引擎与机审决策 — 验收测试"""

import asyncio
import uuid

import pytest

from cgrc.services.policy import Rule
from cgrc.services.policy_registry import reset_active_rules, set_active_rules


def _payload(text: str, scene: str = "post", biz_id: str | None = None):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": "app_demo",
        "scene": scene,
        "biz_content_id": biz_id or str(uuid.uuid4()),
        "content": {"text": text, "images": [], "metadata": {}},
        "context": {"user_id": "u1"},
    }


async def _wait_done(client, content_id: str) -> dict:
    for _ in range(50):
        resp = await client.get(f"/v1/content/{content_id}/visibility")
        data = resp.json()
        if data.get("governance_status") == "completed":
            return data
        await asyncio.sleep(0.02)
    return (await client.get(f"/v1/content/{content_id}/visibility")).json()


@pytest.fixture(autouse=True)
def reset_rules():
    reset_active_rules()
    yield
    reset_active_rules()


class TestCap04PolicyEngine:
    @pytest.mark.asyncio
    async def test_clean_content_passes_post(self, client):
        resp = await client.post("/v1/content/submit", json=_payload("hello world", biz_id="cap04-pass"))
        cid = resp.json()["content_id"]
        final = await _wait_done(client, cid)
        assert final["governance_decision"] == "pass"
        assert final["public_visibility"] == "visible"
        assert final["hit_rule_id"] is None

    @pytest.mark.asyncio
    async def test_clean_comment_becomes_public(self, client):
        resp = await client.post(
            "/v1/content/submit",
            json=_payload("nice comment", scene="comment", biz_id="cap04-comment-pass"),
        )
        final = await _wait_done(client, resp.json()["content_id"])
        assert final["governance_decision"] == "pass"
        assert final["public_visibility"] == "visible"

    @pytest.mark.asyncio
    async def test_spam_blocked_modifiable(self, client):
        resp = await client.post("/v1/content/submit", json=_payload("buy spam now", biz_id="cap04-spam"))
        final = await _wait_done(client, resp.json()["content_id"])
        assert final["governance_decision"] == "block"
        assert final["public_visibility"] == "hidden"
        assert final["author_visibility"] == "visible_with_prompt"
        assert final["hit_rule_id"] == "R-block-spam"

    @pytest.mark.asyncio
    async def test_suspect_sent_to_review(self, client):
        resp = await client.post("/v1/content/submit", json=_payload("looks suspect to me", biz_id="cap04-review"))
        final = await _wait_done(client, resp.json()["content_id"])
        assert final["governance_decision"] == "review"
        assert final["public_visibility"] == "hidden"
        assert final["hit_rule_id"] == "R-review-suspect"

    @pytest.mark.asyncio
    async def test_higher_priority_rule_wins(self, client):
        set_active_rules(
            [
                Rule("R-low", 5, {"field": "content.text", "cmp": "contains", "value": "x"}, "review"),
                Rule("R-high", 10, {"field": "content.text", "cmp": "contains", "value": "x"}, "block"),
            ]
        )
        resp = await client.post("/v1/content/submit", json=_payload("has x word", biz_id="cap04-priority"))
        final = await _wait_done(client, resp.json()["content_id"])
        assert final["hit_rule_id"] == "R-low"
        assert final["governance_decision"] == "review"
