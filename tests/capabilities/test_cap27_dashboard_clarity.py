"""CAP-27 看板指标口径清晰化"""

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


class TestCap27DashboardClarity:
    @pytest.mark.asyncio
    async def test_summary_review_and_appeal_metrics(self, client):
        await _bootstrap(client)
        await client.post(f"/v1/admin/queues/seed-demo?app_id={APP}", headers=_hdr())

        apply_resp = await client.post(
            "/v1/user/u-cap27/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        penalty_id = apply_resp.json()["id"]
        appeal = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-cap27",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "Please review this penalty; context was missing from the report.",
            },
        )
        assert appeal.status_code == 200
        appeal_id = appeal.json()["id"]

        summary = await client.get(f"/v1/dashboard/summary?app_id={APP}")
        assert summary.status_code == 200
        body = summary.json()

        reviews = body["reviews"]
        assert "awaiting" in reviews
        assert reviews["awaiting"] == reviews["pending"] + reviews["in_progress"]

        appeals = body["appeals"]
        assert appeals["unclaimed"] + appeals["claimed"] == appeals["pending_human"]
        assert "machine_rejected" in appeals
        assert "human_completed" in appeals

        claim = await client.post(
            f"/v1/appeals/{appeal_id}/claim",
            json={"reviewer_id": "reviewer-cap27"},
        )
        assert claim.status_code == 200

        summary2 = await client.get(f"/v1/dashboard/summary?app_id={APP}")
        appeals2 = summary2.json()["appeals"]
        assert appeals2["claimed"] >= 1
        assert appeals2["unclaimed"] == appeals2["pending_human"] - appeals2["claimed"]

        wl = body["wordlists"]
        assert wl["total"] >= 0
        assert wl["total_words"] >= 0
        if wl.get("by_list_key", {}).get("unit") == "words":
            assert wl["by_list_key"]["total"] == wl["total_words"]

    @pytest.mark.asyncio
    async def test_appeal_overview_includes_claimed(self, client):
        await _bootstrap(client)
        await client.post(f"/v1/admin/queues/seed-demo?app_id={APP}", headers=_hdr())
        overview = await client.get(f"/v1/appeals/queues/overview?app_id={APP}")
        assert overview.status_code == 200
        row = next((i for i in overview.json()["items"] if i["queue_key"] == "appeal_penalty"), None)
        assert row is not None
        assert "claimed" in row
        assert "unclaimed" in row
