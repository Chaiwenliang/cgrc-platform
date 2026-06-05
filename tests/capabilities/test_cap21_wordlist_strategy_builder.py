"""CAP-21 词库管理 & 策略表单配置"""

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


async def _wait_governance(client, content_id: str) -> dict:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        data = r.json()
        if data.get("governance_status") == "completed":
            return data
        await asyncio.sleep(0.02)
    return (await client.get(f"/v1/content/{content_id}/visibility")).json()


class TestCap21WordlistAndStrategyBuilder:
    @pytest.mark.asyncio
    async def test_wordlist_crud_and_seed(self, client):
        await _bootstrap(client)
        seed = await client.post(f"/v1/admin/wordlists/seed-demo?app_id={APP}", headers=_hdr())
        assert seed.status_code == 200
        assert seed.json()["created"] >= 2
        assert "block_words" in seed.json()["list_keys"]

        listed = await client.get(f"/v1/admin/wordlists?app_id={APP}", headers=_hdr())
        assert listed.status_code == 200
        assert any(w["list_key"] == "block_words" for w in listed.json()["items"])

        created = await client.post(
            "/v1/admin/wordlists",
            headers=_hdr(),
            json={
                "app_id": APP,
                "list_key": "custom_words",
                "display_name": "自定义词表",
                "words": ["badword", "evil"],
            },
        )
        assert created.status_code == 200
        wid = created.json()["id"]

        deleted = await client.delete(f"/v1/admin/wordlists/{wid}", headers=_hdr())
        assert deleted.status_code == 200

    @pytest.mark.asyncio
    async def test_build_config_from_keywords_and_wordlist(self, client):
        await _bootstrap(client)
        kw = await client.post(
            "/v1/strategies/build-config",
            json={"action": "block", "priority": 5, "keywords": ["foo", "bar"]},
        )
        assert kw.status_code == 200
        rules = kw.json()["config"]["rules"]
        assert rules[0]["action"] == "block"
        assert rules[0]["conditions"]["op"] == "or"

        await client.post(f"/v1/admin/wordlists/seed-demo?app_id={APP}", headers=_hdr())
        wl = await client.post(
            "/v1/strategies/build-config",
            json={"action": "review", "wordlist_key": "review_words"},
        )
        assert wl.status_code == 200
        assert wl.json()["config"]["rules"][0]["conditions"]["cmp"] == "contains_wordlist"
        assert wl.json()["config"]["rules"][0]["conditions"]["value"] == "review_words"

        templates = await client.get("/v1/strategies/templates")
        assert "builder_options" in templates.json()

    @pytest.mark.asyncio
    async def test_wordlist_strategy_affects_governance(self, client):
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
                "name": "cap21-wordlist-block",
                "config": built.json()["config"],
            },
        )
        assert created.status_code == 200
        sid = created.json()["id"]
        assert (await client.post(f"/v1/strategies/{sid}/activate")).status_code == 200

        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": f"cap21-{uuid.uuid4().hex[:8]}",
                "content": {"text": "this contains blockedword in text", "images": [], "metadata": {}},
                "context": {"user_id": "u-wl"},
            },
        )
        content_id = submit.json()["content_id"]
        vis = await _wait_governance(client, content_id)
        assert vis["governance_decision"] == "block"
