"""CAP-26 申诉队列概览与队列内任务筛选"""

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


class TestCap26AppealQueueOverview:
    @pytest.mark.asyncio
    async def test_queue_overview_and_detail_tasks(self, client):
        await _bootstrap(client)
        await client.post(f"/v1/admin/queues/seed-demo?app_id={APP}", headers=_hdr())

        apply_resp = await client.post(
            "/v1/user/u-cap26/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        penalty_id = apply_resp.json()["id"]
        created = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-cap26",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "CAP-26 appeal queue overview test.",
            },
        )
        assert created.status_code == 200
        appeal_id = created.json()["id"]

        overview = await client.get(f"/v1/appeals/queues/overview?app_id={APP}")
        assert overview.status_code == 200
        body = overview.json()
        assert body["summary"]["total_tasks"] >= 1
        penalty_row = next((i for i in body["items"] if i["queue_key"] == "appeal_penalty"), None)
        assert penalty_row is not None
        assert penalty_row["awaiting"] >= 1

        detail = await client.get(f"/v1/appeals?app_id={APP}&queue_key=appeal_penalty")
        assert detail.status_code == 200
        detail_body = detail.json()
        assert detail_body["stats"]["awaiting"] >= 1
        assert any(i["id"] == appeal_id for i in detail_body["items"])

        by_pending = await client.get(
            f"/v1/appeals?app_id={APP}&queue_key=appeal_penalty&status=pending_human"
        )
        assert by_pending.status_code == 200
        assert all(i["status"] == "pending_human" for i in by_pending.json()["items"])

        nxt = await client.get(
            f"/v1/appeals/queues/appeal_penalty/next?app_id={APP}&reviewer_id={ADMIN}&auto_claim=true"
        )
        assert nxt.status_code == 200
        next_body = nxt.json()
        assert next_body.get("task") is not None
        assert next_body["task"]["id"] == appeal_id
        assert next_body["task"]["status"] == "pending_human"
        assert next_body["task"].get("assignee_id") == ADMIN
        assert next_body["task"].get("appeal_snapshot") is not None
        assert next_body.get("claimed") is True
