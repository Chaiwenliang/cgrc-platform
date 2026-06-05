"""CAP-23 词表看板 & 各板块联动优化"""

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


class TestCap23WordlistDashboard:
    @pytest.mark.asyncio
    async def test_wordlist_drilldown_and_summary(self, client):
        await _bootstrap(client)
        seed = await client.post(f"/v1/admin/wordlists/seed-demo?app_id={APP}", headers=_hdr())
        assert seed.status_code == 200
        assert seed.json()["created"] >= 2

        drill = await client.get(f"/v1/dashboard/wordlists?app_id={APP}")
        assert drill.status_code == 200
        body = drill.json()
        assert body["total"] >= 2
        assert body["total_words"] > 0
        assert body["enabled"] >= 2
        assert any(i["list_key"] == "block_words" for i in body["items"])
        assert body["by_list_key"]["counts"].get("block_words", 0) > 0

        summary = await client.get(f"/v1/dashboard/summary?app_id={APP}")
        assert summary.status_code == 200
        wl = summary.json()["wordlists"]
        assert wl["total"] >= 2
        assert wl["total_words"] == body["total_words"]
        assert wl["by_list_key"]["counts"].get("block_words", 0) > 0
        assert summary.json()["drilldowns"]["wordlists"] == "/dashboard/wordlists"

    @pytest.mark.asyncio
    async def test_wordlist_drilldown_shows_strategy_refs(self, client):
        await _bootstrap(client)
        await client.post(f"/v1/admin/wordlists/seed-demo?app_id={APP}", headers=_hdr())

        built = await client.post(
            "/v1/strategies/build-config",
            json={"action": "block", "priority": 1, "wordlist_key": "block_words"},
        )
        created = await client.post(
            "/v1/strategies",
            json={
                "app_id": APP,
                "domain": "content",
                "bundle": "default",
                "name": "cap23-wordlist-ref",
                "config": built.json()["config"],
            },
        )
        assert created.status_code == 200

        drill = await client.get(f"/v1/dashboard/wordlists?app_id={APP}")
        block_row = next(i for i in drill.json()["items"] if i["list_key"] == "block_words")
        assert "cap23-wordlist-ref" in block_row["strategy_refs"]

        summary = await client.get(f"/v1/dashboard/summary?app_id={APP}")
        assert summary.json()["wordlists"]["referenced"] >= 1

    @pytest.mark.asyncio
    async def test_registration_drilldown_still_works(self, client):
        await client.post(
            "/v1/register/notify",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-cap23",
                "decision": "allow",
                "context": {"ip": "10.0.0.10"},
            },
        )
        drill = await client.get(f"/v1/dashboard/registrations?app_id={APP}")
        assert drill.status_code == 200
        assert drill.json()["total"] >= 1
        assert drill.json()["items"][0]["user_id"] == "u-cap23"
