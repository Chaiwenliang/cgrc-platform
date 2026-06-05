"""CAP-03 异步治理流水线 — 验收测试"""

import asyncio
import uuid

import pytest


def _submit_payload(biz_id: str | None = None):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": "app_demo",
        "scene": "post",
        "biz_content_id": biz_id or str(uuid.uuid4()),
        "content": {"text": "async governance test"},
        "context": {"user_id": "u1"},
    }


async def _wait_governance(client, content_id: str, timeout: float = 1.0) -> dict:
    deadline = asyncio.get_event_loop().time() + timeout
    while asyncio.get_event_loop().time() < deadline:
        resp = await client.get(f"/v1/content/{content_id}/visibility")
        data = resp.json()
        if data.get("governance_status") == "completed":
            return data
        await asyncio.sleep(0.02)
    resp = await client.get(f"/v1/content/{content_id}/visibility")
    return resp.json()


class TestCap03AsyncGovernance:
    @pytest.mark.asyncio
    async def test_submit_returns_before_governance_completes(self, client):
        resp = await client.post("/v1/content/submit", json=_submit_payload("cap03-immediate"))
        assert resp.status_code == 200
        data = resp.json()
        assert data["governance_status"] == "pending"
        assert data["public_visibility"] == "under_review"

    @pytest.mark.asyncio
    async def test_governance_completes_asynchronously(self, client):
        resp = await client.post("/v1/content/submit", json=_submit_payload("cap03-async"))
        content_id = resp.json()["content_id"]
        final = await _wait_governance(client, content_id)
        assert final["governance_status"] == "completed"
        assert final["public_visibility"] == "visible"
        assert final["governance_decision"] == "pass"

    @pytest.mark.asyncio
    async def test_resubmit_requeues_governance(self, client):
        biz_id = "cap03-resubmit"
        r1 = await client.post("/v1/content/submit", json=_submit_payload(biz_id))
        content_id = r1.json()["content_id"]
        await _wait_governance(client, content_id)

        r2 = await client.post(
            "/v1/content/resubmit",
            json={
                **_submit_payload(biz_id),
                "content": {"text": "edited", "images": [], "metadata": {}},
            },
        )
        assert r2.json()["governance_status"] == "pending"
        final = await _wait_governance(client, content_id)
        assert final["governance_status"] == "completed"
        assert final["version"] == 2

    @pytest.mark.asyncio
    async def test_idempotent_submit_does_not_requeue(self, client):
        payload = _submit_payload("cap03-idem")
        r1 = await client.post("/v1/content/submit", json=payload)
        await _wait_governance(client, r1.json()["content_id"])
        r2 = await client.post("/v1/content/submit", json=payload)
        assert r2.json()["governance_status"] == "completed"
