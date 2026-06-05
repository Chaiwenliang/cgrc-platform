"""CAP-25 人审队列概览与队列内任务筛选"""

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


async def _wait_governance(client, content_id: str) -> None:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        if r.json().get("governance_status") == "completed":
            return
        await asyncio.sleep(0.02)


class TestCap25ReviewQueueOverview:
    @pytest.mark.asyncio
    async def test_queue_overview_and_detail_tasks(self, client):
        await _bootstrap(client)
        await client.post(f"/v1/admin/queues/seed-demo-review?app_id={APP}", headers=_hdr())

        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": f"cap25-{uuid.uuid4().hex[:8]}",
                "content": {"text": "looks suspect to me cap25", "images": [], "metadata": {}},
                "context": {"user_id": "u-cap25"},
            },
        )
        content_id = submit.json()["content_id"]
        await _wait_governance(client, content_id)

        overview = await client.get(f"/v1/reviews/queues/overview?app_id={APP}")
        assert overview.status_code == 200
        body = overview.json()
        assert body["summary"]["total_tasks"] >= 1
        test_row = next((i for i in body["items"] if i["queue_key"] == "review_test_demo"), None)
        assert test_row is not None
        assert test_row["awaiting"] >= 1

        detail = await client.get(f"/v1/reviews?app_id={APP}&queue_key=review_test_demo")
        assert detail.status_code == 200
        assert detail.json()["stats"]["awaiting"] >= 1
        assert len(detail.json()["items"]) >= 1

        by_pending = await client.get(
            f"/v1/reviews?app_id={APP}&queue_key=review_test_demo&status=pending"
        )
        assert by_pending.status_code == 200
        assert all(i["status"] == "pending" for i in by_pending.json()["items"])

    @pytest.mark.asyncio
    async def test_queue_next_review_stream(self, client):
        await _bootstrap(client)
        await client.post(f"/v1/admin/queues/seed-demo-review?app_id={APP}", headers=_hdr())

        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": f"cap25-stream-{uuid.uuid4().hex[:8]}",
                "content": {"text": "looks suspect stream cap25", "images": [], "metadata": {}},
                "context": {"user_id": "u-cap25-stream"},
            },
        )
        await _wait_governance(client, submit.json()["content_id"])

        nxt = await client.get(
            f"/v1/reviews/queues/review_test_demo/next?app_id={APP}&reviewer_id={ADMIN}&auto_claim=true"
        )
        assert nxt.status_code == 200
        body = nxt.json()
        assert body.get("task") is not None
        assert body["task"]["status"] == "in_progress"
        assert body["task"].get("content_snapshot") is not None
        assert body["claimed"] is True
