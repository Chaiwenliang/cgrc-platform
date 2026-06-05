"""CAP-07 曝光 tier / weight — 验收测试"""

import asyncio
import uuid

import pytest

APP = "app_demo"


def _submit(text: str = "hello world", biz_id: str | None = None):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": APP,
        "scene": "post",
        "biz_content_id": biz_id or str(uuid.uuid4()),
        "content": {"text": text, "images": [], "metadata": {}},
        "context": {"user_id": "u1"},
    }


async def _wait_done(client, content_id: str) -> dict:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        data = r.json()
        if data.get("governance_status") == "completed":
            return data
        await asyncio.sleep(0.02)
    return (await client.get(f"/v1/content/{content_id}/visibility")).json()


class TestCap07Exposure:
    @pytest.mark.asyncio
    async def test_pass_content_gets_initial_cold_tier(self, client):
        resp = await client.post("/v1/content/submit", json=_submit(biz_id="cap07-pass"))
        cid = resp.json()["content_id"]
        final = await _wait_done(client, cid)
        assert final["governance_decision"] == "pass"
        assert final["exposure_tier"] == "L1_cold"
        assert final["exposure_weight"] == 0.3

    @pytest.mark.asyncio
    async def test_blocked_content_gets_zero_tier(self, client):
        resp = await client.post("/v1/content/submit", json=_submit("buy spam now", biz_id="cap07-block"))
        cid = resp.json()["content_id"]
        final = await _wait_done(client, cid)
        assert final["governance_decision"] == "block"
        assert final["exposure_tier"] == "L0_zero"
        assert final["exposure_weight"] == 0.0

    @pytest.mark.asyncio
    async def test_get_exposure_endpoint(self, client):
        resp = await client.post("/v1/content/submit", json=_submit(biz_id="cap07-get"))
        cid = resp.json()["content_id"]
        await _wait_done(client, cid)
        r = await client.get(f"/v1/content/{cid}/exposure")
        assert r.status_code == 200
        data = r.json()
        assert data["content_id"] == cid
        assert data["exposure_tier"] == "L1_cold"
        assert data["exposure_weight"] == 0.3
        assert data["public_visibility"] == "visible"

    @pytest.mark.asyncio
    async def test_metrics_boost_to_normal_tier(self, client):
        resp = await client.post("/v1/content/submit", json=_submit(biz_id="cap07-boost"))
        cid = resp.json()["content_id"]
        await _wait_done(client, cid)
        r = await client.post(
            "/v1/metrics/report",
            json={"app_id": APP, "content_id": cid, "metrics": {"likes": 10, "reports": 0}},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["exposure_tier"] == "L2_normal"
        assert data["exposure_weight"] == 1.0
        assert data["updated"] is True

        exp = await client.get(f"/v1/content/{cid}/exposure")
        assert exp.json()["exposure_tier"] == "L2_normal"
        assert exp.json()["metrics"]["likes"] == 10

    @pytest.mark.asyncio
    async def test_metrics_demote_on_high_reports(self, client):
        resp = await client.post("/v1/content/submit", json=_submit(biz_id="cap07-demote"))
        cid = resp.json()["content_id"]
        await _wait_done(client, cid)
        r = await client.post(
            "/v1/metrics/report",
            json={"app_id": APP, "content_id": cid, "metrics": {"likes": 0, "reports": 3}},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["exposure_tier"] == "L_neg_demote"
        assert data["exposure_weight"] == 0.1

        exp = await client.get(f"/v1/content/{cid}/exposure")
        assert exp.json()["public_visibility"] == "demoted"

    @pytest.mark.asyncio
    async def test_batch_exposure(self, client):
        r1 = await client.post("/v1/content/submit", json=_submit(biz_id="cap07-batch-1"))
        r2 = await client.post("/v1/content/submit", json=_submit(biz_id="cap07-batch-2"))
        cid1, cid2 = r1.json()["content_id"], r2.json()["content_id"]
        await _wait_done(client, cid1)
        await _wait_done(client, cid2)
        r = await client.post("/v1/content/batch-exposure", json={"content_ids": [cid1, cid2]})
        assert r.status_code == 200
        items = {i["content_id"]: i for i in r.json()["items"]}
        assert len(items) == 2
        assert items[cid1]["exposure_tier"] == "L1_cold"
        assert items[cid2]["exposure_tier"] == "L1_cold"

    @pytest.mark.asyncio
    async def test_metrics_wrong_app_returns_404(self, client):
        resp = await client.post("/v1/content/submit", json=_submit(biz_id="cap07-wrong-app"))
        cid = resp.json()["content_id"]
        await _wait_done(client, cid)
        r = await client.post(
            "/v1/metrics/report",
            json={"app_id": "other_app", "content_id": cid, "metrics": {"likes": 10}},
        )
        assert r.status_code == 404
