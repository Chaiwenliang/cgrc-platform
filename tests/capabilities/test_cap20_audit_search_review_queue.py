"""CAP-20 操作日志检索 & 人审测试队列"""

import asyncio
import uuid

import pytest

APP = "app_demo"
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
                },
                {
                    "reviewer_id": "reviewer-cap20",
                    "display_name": "审核员",
                    "role": "reviewer",
                    "app_ids": [APP],
                },
            ]
        },
    )


def _hdr(reviewer_id: str = ADMIN) -> dict[str, str]:
    return {"X-Operator-Id": reviewer_id}


async def _wait_governance(client, content_id: str) -> None:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        if r.json().get("governance_status") == "completed":
            return
        await asyncio.sleep(0.02)


async def _wait_review_task(client, content_id: str) -> dict:
    for _ in range(50):
        r = await client.get(f"/v1/reviews?app_id={APP}&status=pending")
        items = [i for i in r.json()["items"] if i["content_id"] == content_id]
        if items:
            return items[0]
        await asyncio.sleep(0.02)
    raise AssertionError("review task not found")


class TestCap20AuditSearchAndReviewQueue:
    @pytest.mark.asyncio
    async def test_audit_log_search_by_action_and_operator(self, client):
        await _bootstrap(client)
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": "cap20-audit",
                "content": {"text": "looks suspect to me", "images": [], "metadata": {}},
                "context": {"user_id": "u-cap20"},
            },
        )
        content_id = submit.json()["content_id"]
        await _wait_governance(client, content_id)
        task = await _wait_review_task(client, content_id)
        await client.post(f"/v1/reviews/{task['id']}/claim", json={"reviewer_id": "reviewer-cap20"})
        await client.post(
            f"/v1/reviews/{task['id']}/decide",
            json={"reviewer_id": "reviewer-cap20", "decision": "approve", "note": "cap20 ok"},
        )

        by_action = await client.get(
            f"/v1/admin/audit-logs?app_id={APP}&action=review_decide",
            headers=_hdr(),
        )
        assert by_action.status_code == 200
        assert by_action.json()["total"] >= 1
        assert all(i["action"] == "review_decide" for i in by_action.json()["items"])

        by_operator = await client.get(
            f"/v1/admin/audit-logs?app_id={APP}&operator_id=reviewer-cap20",
            headers=_hdr(),
        )
        assert by_operator.status_code == 200
        assert by_operator.json()["total"] >= 1

        by_q = await client.get(
            f"/v1/admin/audit-logs?app_id={APP}&q=cap20+ok",
            headers=_hdr(),
        )
        assert by_q.status_code == 200
        assert by_q.json()["total"] >= 1

    @pytest.mark.asyncio
    async def test_seed_demo_review_queues_for_reviewer(self, client):
        await _bootstrap(client)
        seed = await client.post(
            f"/v1/admin/queues/seed-demo-review?app_id={APP}",
            headers=_hdr("reviewer-cap20"),
        )
        assert seed.status_code == 200
        assert seed.json()["created"] >= 4
        assert "review_test_demo" in seed.json()["queue_keys"]

        listed = await client.get(
            f"/v1/admin/queues?app_id={APP}&queue_kind=review",
            headers=_hdr("reviewer-cap20"),
        )
        keys = {q["queue_key"] for q in listed.json()["items"]}
        assert "review_test_demo" in keys

    @pytest.mark.asyncio
    async def test_review_test_queue_filters_post_tasks(self, client):
        await _bootstrap(client)
        await client.post(f"/v1/admin/queues/seed-demo-review?app_id={APP}", headers=_hdr())

        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": f"cap20-queue-{uuid.uuid4().hex[:8]}",
                "content": {"text": "looks suspect to me", "images": [], "metadata": {}},
                "context": {"user_id": "u-queue"},
            },
        )
        content_id = submit.json()["content_id"]
        await _wait_governance(client, content_id)
        await _wait_review_task(client, content_id)

        all_pending = await client.get(f"/v1/reviews?app_id={APP}&status=pending")
        test_queue = await client.get(
            f"/v1/reviews?app_id={APP}&status=pending&queue_key=review_test_demo",
        )
        assert test_queue.status_code == 200
        test_ids = {i["content_id"] for i in test_queue.json()["items"]}
        assert content_id in test_ids
        assert len(test_queue.json()["items"]) <= len(all_pending.json()["items"])
