"""CAP-01 内容接入与初始可见性 — 验收测试

全部通过 = CAP-01 完成，可进入下一能力。
"""

import uuid

import pytest


def _submit_payload(
    scene: str = "post",
    biz_id: str | None = None,
    user_id: str = "u1",
    text: str = "hello",
):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": "app_demo",
        "scene": scene,
        "biz_content_id": biz_id or str(uuid.uuid4()),
        "content": {"text": text, "images": [], "metadata": {}},
        "context": {"user_id": user_id},
    }


class TestCap01Submit:
    """TC-C-001 ~ TC-C-003 + ad"""

    @pytest.mark.asyncio
    async def test_post_initial_visibility(self, client):
        resp = await client.post("/v1/content/submit", json=_submit_payload("post"))
        assert resp.status_code == 200
        data = resp.json()
        assert data["accepted"] is True
        assert data["public_visibility"] == "under_review"
        assert data["author_visibility"] == "visible"
        assert data["version"] == 1
        assert data["trace_id"]

    @pytest.mark.asyncio
    async def test_comment_initial_visibility(self, client):
        resp = await client.post("/v1/content/submit", json=_submit_payload("comment"))
        assert resp.status_code == 200
        data = resp.json()
        assert data["public_visibility"] == "hidden"
        assert data["author_visibility"] == "visible"

    @pytest.mark.asyncio
    async def test_ad_initial_visibility(self, client):
        resp = await client.post("/v1/content/submit", json=_submit_payload("ad"))
        assert resp.status_code == 200
        data = resp.json()
        assert data["public_visibility"] == "hidden"
        assert data["author_visibility"] == "visible"

    @pytest.mark.asyncio
    async def test_idempotent_submit(self, client):
        payload = _submit_payload("post", biz_id="idem-cap01-001")
        r1 = await client.post("/v1/content/submit", json=payload)
        r2 = await client.post("/v1/content/submit", json=payload)
        assert r1.json()["content_id"] == r2.json()["content_id"]
        assert r1.json()["trace_id"] == r2.json()["trace_id"]


class TestCap01Resubmit:
    @pytest.mark.asyncio
    async def test_resubmit_bumps_version_and_resets_visibility(self, client):
        biz_id = "resubmit-cap01-001"
        r1 = await client.post("/v1/content/submit", json=_submit_payload("post", biz_id=biz_id))
        content_id = r1.json()["content_id"]
        old_trace = r1.json()["trace_id"]

        resubmit = _submit_payload("post", biz_id=biz_id, text="edited")
        r2 = await client.post("/v1/content/resubmit", json=resubmit)
        assert r2.status_code == 200
        data = r2.json()
        assert data["content_id"] == content_id
        assert data["version"] == 2
        assert data["trace_id"] != old_trace
        assert data["public_visibility"] == "under_review"

    @pytest.mark.asyncio
    async def test_resubmit_not_found(self, client):
        resp = await client.post(
            "/v1/content/resubmit",
            json=_submit_payload("post", biz_id="never-submitted"),
        )
        assert resp.status_code == 404


class TestCap01VisibilityQuery:
    @pytest.mark.asyncio
    async def test_get_visibility(self, client):
        r = await client.post("/v1/content/submit", json=_submit_payload("comment"))
        cid = r.json()["content_id"]
        vis = await client.get(f"/v1/content/{cid}/visibility")
        assert vis.status_code == 200
        assert vis.json()["public_visibility"] == "hidden"
        assert vis.json()["version"] == 1

    @pytest.mark.asyncio
    async def test_get_visibility_not_found(self, client):
        resp = await client.get("/v1/content/nonexistent-id/visibility")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_batch_visibility(self, client):
        r1 = await client.post("/v1/content/submit", json=_submit_payload("post"))
        r2 = await client.post("/v1/content/submit", json=_submit_payload("comment"))
        ids = [r1.json()["content_id"], r2.json()["content_id"], "missing"]
        resp = await client.post("/v1/content/batch-visibility", json={"content_ids": ids})
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert len(items) == 2
