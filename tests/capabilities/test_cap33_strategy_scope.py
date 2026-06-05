"""CAP-33 策略细粒度：产品/场景范围、队列、模型链路 — 验收测试"""

import asyncio
import uuid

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
    await client.post(
        "/v1/admin/apps",
        headers=_hdr(),
        json={
            "app_key": APP,
            "display_name": "Demo",
            "products": [
                {
                    "product_key": "feed",
                    "display_name": "信息流",
                    "scenes": ["post", "comment"],
                    "enabled": True,
                }
            ],
        },
    )
    await client.post(f"/v1/admin/queues/seed-demo-review?app_id={APP}", headers=_hdr())


def _submit(text: str, scene: str = "post"):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": APP,
        "scene": scene,
        "biz_content_id": str(uuid.uuid4()),
        "content": {"text": text, "images": [], "metadata": {}},
        "context": {"user_id": "u-cap33"},
    }


async def _wait_governance(client, content_id: str) -> dict:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        data = r.json()
        if data.get("governance_status") == "completed":
            return data
        await asyncio.sleep(0.02)
    return (await client.get(f"/v1/content/{content_id}/visibility")).json()


class TestCap33StrategyScope:
    @pytest.mark.asyncio
    async def test_schema_and_build_config_v2(self, client):
        schema = await client.get("/v1/strategies/schema")
        assert schema.status_code == 200
        assert schema.json()["schema_version"] == 2

        built = await client.post(
            "/v1/strategies/build-config",
            json={
                "action": "review",
                "keywords": ["cap33scope"],
                "scope": {"product_keys": ["feed"], "scenes": ["post"]},
                "disposition": {"review_queue_key": "review_post_default", "qc_mode": "model_advisory"},
                "model_pipeline": {
                    "content_pre_review": {"mode": "advisory", "attach_to_human": True},
                    "content_qc": {"mode": "model_advisory"},
                },
            },
        )
        assert built.status_code == 200
        cfg = built.json()["config"]
        assert cfg["schema_version"] == 2
        assert cfg["scope"]["scenes"] == ["post"]
        assert cfg["rules"][0]["disposition"]["review_queue_key"] == "review_post_default"

    @pytest.mark.asyncio
    async def test_scene_scope_skips_non_matching_content(self, client):
        await _bootstrap(client)
        created = await client.post(
            "/v1/strategies",
            headers=_hdr(),
            json={
                "app_id": APP,
                "domain": "content",
                "bundle": "default",
                "name": "cap33-post-only",
                "config": {
                    "schema_version": 2,
                    "scope": {"product_keys": [], "scenes": ["post"]},
                    "model_pipeline": {"content_pre_review": {"mode": "off"}, "content_qc": {"mode": "off"}},
                    "rules": [
                        {
                            "rule_id": "R-cap33-post",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "cap33only"},
                            "action": "block",
                        }
                    ],
                },
            },
        )
        assert created.status_code == 200
        sid = created.json()["id"]
        await client.post(f"/v1/strategies/{sid}/activate", headers=_hdr())

        r_post = await client.post("/v1/content/submit", json=_submit("cap33only", scene="post"))
        post_id = r_post.json()["content_id"]
        post_vis = await _wait_governance(client, post_id)
        assert post_vis["governance_decision"] == "block"

        r_comment = await client.post("/v1/content/submit", json=_submit("cap33only", scene="comment"))
        comment_id = r_comment.json()["content_id"]
        comment_vis = await _wait_governance(client, comment_id)
        assert comment_vis["governance_decision"] == "pass"

    @pytest.mark.asyncio
    async def test_review_queue_and_model_hints_on_enqueue(self, client):
        await _bootstrap(client)
        created = await client.post(
            "/v1/strategies",
            headers=_hdr(),
            json={
                "app_id": APP,
                "domain": "content",
                "bundle": "default",
                "name": "cap33-review-queue",
                "config": {
                    "schema_version": 2,
                    "scope": {"product_keys": [], "scenes": []},
                    "model_pipeline": {
                        "content_pre_review": {"mode": "advisory", "attach_to_human": True},
                        "content_qc": {"mode": "off"},
                    },
                    "rules": [
                        {
                            "rule_id": "R-cap33-rev",
                            "priority": 1,
                            "conditions": {"field": "content.text", "cmp": "contains", "value": "cap33review"},
                            "action": "review",
                            "disposition": {"review_queue_key": "review_post_default", "qc_mode": "human"},
                        }
                    ],
                },
            },
        )
        sid = created.json()["id"]
        await client.post(f"/v1/strategies/{sid}/activate", headers=_hdr())

        sub = await client.post("/v1/content/submit", json=_submit("cap33review text"))
        cid = sub.json()["content_id"]
        await _wait_governance(client, cid)

        reviews = await client.get(f"/v1/reviews?app_id={APP}&status=pending")
        items = [i for i in reviews.json()["items"] if i["content_id"] == cid]
        assert len(items) == 1
        assert items[0].get("queue_key") == "review_post_default"
        assert items[0].get("model_hints") is not None
