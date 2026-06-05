"""CAP-34 跟进：人审 model_hints、申诉策略链路、治理 trace 可观测 — 验收测试"""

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
    await client.post(f"/v1/admin/queues/seed-demo?app_id={APP}", headers=_hdr())
    await client.post(f"/v1/admin/queues/seed-demo-review?app_id={APP}", headers=_hdr())


def _submit(text: str, scene: str = "post"):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": APP,
        "scene": scene,
        "biz_content_id": str(uuid.uuid4()),
        "content": {"text": text, "images": [], "metadata": {}},
        "context": {"user_id": "u-cap34"},
    }


async def _wait_governance(client, content_id: str) -> dict:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        data = r.json()
        if data.get("governance_status") == "completed":
            return data
        await asyncio.sleep(0.02)
    return (await client.get(f"/v1/content/{content_id}/visibility")).json()


async def _activate_strategy(client, config: dict, *, name: str = "cap34-strategy") -> str:
    created = await client.post(
        "/v1/strategies",
        headers=_hdr(),
        json={
            "app_id": APP,
            "domain": "content",
            "bundle": "default",
            "name": name,
            "config": config,
        },
    )
    assert created.status_code == 200, created.text
    sid = created.json()["id"]
    act = await client.post(f"/v1/strategies/{sid}/activate", headers=_hdr())
    assert act.status_code == 200, act.text
    return sid


class TestCap34GovernanceObservability:
    @pytest.mark.asyncio
    async def test_content_trace_has_governance_resolution(self, client):
        await _bootstrap(client)
        await _activate_strategy(
            client,
            {
                "schema_version": 2,
                "scope": {"product_keys": [], "scenes": []},
                "model_pipeline": {"content_pre_review": {"mode": "off"}, "content_qc": {"mode": "off"}},
                "rules": [
                    {
                        "rule_id": "R-cap34-trace",
                        "priority": 1,
                        "conditions": {"field": "content.text", "cmp": "contains", "value": "cap34trace"},
                        "action": "review",
                    }
                ],
            },
            name="cap34-trace",
        )
        sub = await client.post("/v1/content/submit", json=_submit("cap34trace keyword", scene="post"))
        assert sub.status_code == 200
        content_id = sub.json()["content_id"]
        await _wait_governance(client, content_id)

        trace = await client.get(f"/v1/dashboard/content/{content_id}/trace", params={"app_id": APP})
        assert trace.status_code == 200
        body = trace.json()
        resolution = body["content"].get("governance_resolution")
        assert isinstance(resolution, dict)
        assert resolution.get("scene") == "post"
        assert "scope_matched" in resolution
        kinds = [e["kind"] for e in body.get("timeline") or []]
        assert "strategy" in kinds

    @pytest.mark.asyncio
    async def test_review_list_returns_model_hints(self, client):
        await _bootstrap(client)
        await _activate_strategy(
            client,
            {
                "schema_version": 2,
                "scope": {"product_keys": [], "scenes": []},
                "model_pipeline": {
                    "content_pre_review": {"mode": "advisory", "attach_to_human": True},
                    "content_qc": {"mode": "off"},
                },
                "rules": [
                    {
                        "rule_id": "R-cap34-rev",
                        "priority": 1,
                        "conditions": {"field": "content.text", "cmp": "contains", "value": "cap34review"},
                        "action": "review",
                        "disposition": {"review_queue_key": "review_test_demo", "qc_mode": "human"},
                    }
                ],
            },
            name="cap34-review",
        )
        sub = await client.post("/v1/content/submit", json=_submit("cap34review llm_pre_review", scene="post"))
        content_id = sub.json()["content_id"]
        await _wait_governance(client, content_id)

        listed = await client.get("/v1/reviews", params={"app_id": APP, "queue_key": "review_test_demo"})
        assert listed.status_code == 200
        items = [i for i in listed.json()["items"] if i["content_id"] == content_id]
        assert len(items) == 1
        assert items[0].get("queue_key") == "review_test_demo"
        assert items[0].get("model_hints") is not None

    @pytest.mark.asyncio
    async def test_appeal_submit_exposes_queue_and_hints(self, client):
        await _bootstrap(client)
        await _activate_strategy(
            client,
            {
                "schema_version": 2,
                "scope": {"product_keys": [], "scenes": []},
                "model_pipeline": {
                    "content_pre_review": {"mode": "off"},
                    "content_qc": {"mode": "off"},
                    "appeal_pre_review": {"mode": "advisory", "attach_to_human": True},
                    "appeal_qc": {"mode": "off"},
                },
                "rules": [
                    {
                        "rule_id": "R-cap34-appeal",
                        "priority": 1,
                        "conditions": {"field": "content.text", "cmp": "contains", "value": "unused"},
                        "action": "pass",
                        "disposition": {"appeal_queue_key": "appeal_penalty"},
                    }
                ],
            },
            name="cap34-appeal",
        )
        apply_resp = await client.post(
            "/v1/user/u-cap34/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        assert apply_resp.status_code == 200
        penalty_id = apply_resp.json()["id"]
        created = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-cap34",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "appeal_pre_review Please review; I disagree with the mute.",
            },
        )
        assert created.status_code == 200
        body = created.json()
        assert body["status"] == "pending_human"
        assert body.get("queue_key") == "appeal_penalty"
        assert body.get("model_hints") is not None
