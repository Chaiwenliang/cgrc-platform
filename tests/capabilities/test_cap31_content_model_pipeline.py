"""CAP-27 内容链路模型预审/质检 — 验收测试"""

import asyncio
import uuid

import pytest

APP = "app_cap31"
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
    await client.post(
        "/v1/admin/apps",
        headers={"X-Operator-Id": ADMIN},
        json={
            "app_key": APP,
            "display_name": "CAP31 模型链路",
            "products": [
                {"product_key": "feed", "display_name": "信息流", "scenes": ["post"], "enabled": True}
            ],
        },
    )


async def _enable_model_slots(client):
    await client.put(
        f"/v1/admin/model-config?app_id={APP}",
        headers={"X-Operator-Id": ADMIN},
        json={
            "content_pre_review": {"enabled": True, "use_platform_default": False, "base_url": "", "model": ""},
            "content_qc": {"enabled": True, "use_platform_default": False, "base_url": "", "model": ""},
        },
    )


async def _wait_done(client, content_id: str) -> dict:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        body = r.json()
        if body.get("governance_status") == "completed":
            return body
        await asyncio.sleep(0.02)
    raise AssertionError("governance not completed")


class TestCap31ContentModelPipeline:
    @pytest.mark.asyncio
    async def test_pre_review_blocks_offline_marker(self, client):
        await _bootstrap(client)
        await _enable_model_slots(client)
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": f"cap31-block-{uuid.uuid4().hex[:8]}",
                "content": {"text": "hello llm_pre_block marker", "images": [], "metadata": {}},
                "context": {"user_id": "u1"},
            },
        )
        assert submit.status_code == 200
        content_id = submit.json()["content_id"]
        vis = await _wait_done(client, content_id)
        assert vis["governance_decision"] == "block"

        trace = await client.get(f"/v1/dashboard/content/{content_id}/trace?app_id={APP}")
        assert trace.status_code == 200
        kinds = [t["kind"] for t in trace.json()["timeline"]]
        assert "model" in kinds

    @pytest.mark.asyncio
    async def test_qc_escalates_to_review(self, client):
        await _bootstrap(client)
        await _enable_model_slots(client)
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": f"cap31-qc-{uuid.uuid4().hex[:8]}",
                "content": {"text": "safe text llm_qc_review please", "images": [], "metadata": {}},
                "context": {"user_id": "u2"},
            },
        )
        content_id = submit.json()["content_id"]
        vis = await _wait_done(client, content_id)
        assert vis["governance_decision"] == "review"

    @pytest.mark.asyncio
    async def test_model_disabled_skips_steps(self, client):
        await _bootstrap(client)
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": f"cap31-plain-{uuid.uuid4().hex[:8]}",
                "content": {"text": "plain hello", "images": [], "metadata": {}},
                "context": {"user_id": "u3"},
            },
        )
        content_id = submit.json()["content_id"]
        vis = await _wait_done(client, content_id)
        assert vis["governance_decision"] == "pass"
        trace = await client.get(f"/v1/dashboard/content/{content_id}/trace?app_id={APP}")
        assert "model" not in [t["kind"] for t in trace.json()["timeline"]]
