"""CAP-19 内容明细检索 & 治理链路追踪"""

import asyncio
import uuid

import pytest

APP = "app_demo"
SECRET = "test-secret-key"
ADMIN = "platform-admin"


def _hdr(reviewer_id: str = ADMIN) -> dict[str, str]:
    return {"X-Operator-Id": reviewer_id}


async def _wait_governance(client, content_id: str) -> None:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        if r.json().get("governance_status") == "completed":
            return
        await asyncio.sleep(0.02)
    raise AssertionError("governance not completed")


class TestCap19ContentSearchTrace:
    @pytest.mark.asyncio
    async def test_content_search_by_biz_id_and_keyword(self, client):
        biz_id = f"cap19-search-{uuid.uuid4().hex[:8]}"
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": biz_id,
                "content": {"text": "cap19 unique keyword alpha", "images": [], "metadata": {}},
                "context": {"user_id": "u-cap19"},
            },
        )
        assert submit.status_code == 200
        content_id = submit.json()["content_id"]
        await _wait_governance(client, content_id)

        by_biz = await client.get(f"/v1/dashboard/content?app_id={APP}&biz_content_id={biz_id}")
        assert by_biz.status_code == 200
        assert any(i["biz_content_id"] == biz_id for i in by_biz.json()["items"])

        by_q = await client.get(f"/v1/dashboard/content?app_id={APP}&q=cap19+unique+keyword")
        assert by_q.status_code == 200
        assert any(i["content_id"] == content_id for i in by_q.json()["items"])

        by_author = await client.get(f"/v1/dashboard/content?app_id={APP}&author_user_id=u-cap19")
        assert by_author.status_code == 200
        assert any(i["content_id"] == content_id for i in by_author.json()["items"])

    @pytest.mark.asyncio
    async def test_content_trace_includes_governance_and_webhook(self, client):
        from cgrc.services.webhook_store import get_memory_webhook_store

        store = get_memory_webhook_store()
        await client.post(
            "/v1/webhooks/subscriptions",
            json={
                "app_id": APP,
                "url": "memory://cap19-trace",
                "secret": SECRET,
                "events": ["content.governance_completed", "review.task_created"],
            },
        )
        biz_id = f"cap19-trace-{uuid.uuid4().hex[:8]}"
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": biz_id,
                "content": {"text": "looks suspect to me cap19", "images": [], "metadata": {}},
                "context": {"user_id": "u-trace"},
            },
        )
        content_id = submit.json()["content_id"]
        await _wait_governance(client, content_id)

        for _ in range(50):
            if store.captured_events:
                break
            await asyncio.sleep(0.02)

        trace = await client.get(f"/v1/dashboard/content/{content_id}/trace?app_id={APP}")
        assert trace.status_code == 200
        body = trace.json()
        assert body["content"]["content_id"] == content_id
        assert body["content"]["biz_content_id"] == biz_id
        assert body["content"]["governance_decision"] == "review"
        assert len(body["reviews"]) >= 1
        assert any(d["event_type"] == "content.governance_completed" for d in body["webhook_deliveries"])
        kinds = {t["kind"] for t in body["timeline"]}
        assert "governance" in kinds
        assert "webhook" in kinds
        assert "review" in kinds

    @pytest.mark.asyncio
    async def test_content_trace_not_found(self, client):
        resp = await client.get(f"/v1/dashboard/content/{uuid.uuid4()}/trace?app_id={APP}")
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_review_decide_appears_in_trace(self, client):
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": f"cap19-review-{uuid.uuid4().hex[:8]}",
                "content": {"text": "looks suspect to me", "images": [], "metadata": {}},
                "context": {"user_id": "u-review"},
            },
        )
        content_id = submit.json()["content_id"]
        await _wait_governance(client, content_id)

        reviews = await client.get(f"/v1/reviews?app_id={APP}&status=pending")
        review = next(r for r in reviews.json()["items"] if r["content_id"] == content_id)
        claim = await client.post(
            f"/v1/reviews/{review['id']}/claim",
            json={"reviewer_id": "reviewer-cap19"},
        )
        assert claim.status_code == 200
        decide = await client.post(
            f"/v1/reviews/{review['id']}/decide",
            json={"reviewer_id": "reviewer-cap19", "decision": "approve", "note": "ok"},
        )
        assert decide.status_code == 200

        trace = await client.get(f"/v1/dashboard/content/{content_id}/trace?app_id={APP}")
        assert trace.status_code == 200
        actions = {log["action"] for log in trace.json()["audit_logs"]}
        assert "review_decide" in actions
        titles = [t["title"] for t in trace.json()["timeline"]]
        assert any("人审结案" in t for t in titles)

    @pytest.mark.asyncio
    async def test_content_filter_by_scene_and_date(self, client):
        biz_id = f"cap19-scene-{uuid.uuid4().hex[:8]}"
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "comment",
                "biz_content_id": biz_id,
                "content": {"text": "cap19 scene filter comment", "images": [], "metadata": {}},
                "context": {"user_id": "u-scene"},
            },
        )
        assert submit.status_code == 200
        content_id = submit.json()["content_id"]
        await _wait_governance(client, content_id)

        by_scene = await client.get(f"/v1/dashboard/content?app_id={APP}&scene=comment&biz_content_id={biz_id}")
        assert by_scene.status_code == 200
        assert any(i["content_id"] == content_id for i in by_scene.json()["items"])

        by_post = await client.get(f"/v1/dashboard/content?app_id={APP}&scene=post&biz_content_id={biz_id}")
        assert by_post.status_code == 200
        assert not any(i["content_id"] == content_id for i in by_post.json()["items"])

    @pytest.mark.asyncio
    async def test_content_governance_patch_requires_permission(self, client):
        await client.post(
            "/v1/admin/reviewers/batch",
            json={
                "items": [
                    {
                        "reviewer_id": ADMIN,
                        "display_name": "平台管理员",
                        "role": "platform_admin",
                        "app_ids": [],
                    },
                    {
                        "reviewer_id": "reviewer-cap19",
                        "display_name": "审核员",
                        "role": "reviewer",
                        "app_ids": [APP],
                    },
                ]
            },
            headers=_hdr(ADMIN),
        )
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": f"cap19-patch-{uuid.uuid4().hex[:8]}",
                "content": {"text": "patch test content", "images": [], "metadata": {}},
                "context": {"user_id": "u-patch"},
            },
        )
        content_id = submit.json()["content_id"]
        await _wait_governance(client, content_id)

        denied = await client.patch(
            f"/v1/admin/content/{content_id}/governance",
            headers={"X-Operator-Id": "reviewer-cap19"},
            json={"app_id": APP, "governance_decision": "pass", "note": "nope"},
        )
        assert denied.status_code == 403

        ok = await client.patch(
            f"/v1/admin/content/{content_id}/governance",
            headers={"X-Operator-Id": "platform-admin"},
            json={"app_id": APP, "governance_decision": "pass", "note": "manual fix"},
        )
        assert ok.status_code == 200
        assert ok.json()["content"]["governance_decision"] == "pass"

        trace = await client.get(f"/v1/dashboard/content/{content_id}/trace?app_id={APP}")
        actions = {log["action"] for log in trace.json()["audit_logs"]}
        assert "content_governance_patch" in actions
