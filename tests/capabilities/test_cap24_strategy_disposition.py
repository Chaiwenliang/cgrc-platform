"""CAP-24 策略处置细化：动作分级、阈值、私信推送、影响统计"""

import asyncio
import uuid

import pytest

from cgrc.core.enums import GovernanceDecision, PublicVisibility
from cgrc.services.webhook_store import get_memory_webhook_store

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


async def _activate_wordlist_strategy(client, *, action: str, wordlist_key: str, name: str, notify: bool = False):
    await client.post(f"/v1/admin/wordlists/seed-demo?app_id={APP}", headers=_hdr())
    body = {"action": action, "priority_tier": "P0", "wordlist_key": wordlist_key}
    if notify:
        body["notify_private_message"] = True
        body["notify_template_key"] = f"disposition_{action}"
    built = await client.post("/v1/strategies/build-config", json=body)
    assert built.status_code == 200
    created = await client.post(
        "/v1/strategies",
        json={
            "app_id": APP,
            "domain": "content",
            "bundle": "default",
            "name": name,
            "config": built.json()["config"],
        },
    )
    sid = created.json()["id"]
    assert (await client.post(f"/v1/strategies/{sid}/activate")).status_code == 200
    return built.json()["config"]["rules"][0]["rule_id"]


class TestCap24StrategyDisposition:
    @pytest.mark.asyncio
    async def test_builder_options_include_new_actions_and_tiers(self, client):
        resp = await client.get("/v1/strategies/templates")
        assert resp.status_code == 200
        body = resp.json()
        keys = {a["key"] for a in body["builder_options"]["content_actions"]}
        assert {"demote", "fold", "author_only"}.issubset(keys)
        assert len(body["builder_options"]["priority_tiers"]) >= 4
        assert body["builder_options"]["threshold_fields"]

        built = await client.post(
            "/v1/strategies/build-config",
            json={
                "action": "demote",
                "priority_tier": "P1",
                "keywords": ["hot"],
                "likes_threshold": 5,
                "notify_private_message": True,
            },
        )
        assert built.status_code == 200
        rule = built.json()["config"]["rules"][0]
        assert rule["action"] == "demote"
        assert rule["priority"] == 10
        assert rule["priority_tier"] == "P1"
        assert rule.get("notify", {}).get("channel") == "private_message"

    @pytest.mark.asyncio
    async def test_demote_and_author_only_governance(self, client):
        await _bootstrap(client)

        demote_rid = await _activate_wordlist_strategy(
            client, action="demote", wordlist_key="block_words", name="cap24-demote"
        )
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": f"cap24-demote-{uuid.uuid4().hex[:6]}",
                "content": {"text": "has blockedword inside", "images": [], "metadata": {}},
                "context": {"user_id": "u-demote"},
            },
        )
        vis = await _wait_governance(client, submit.json()["content_id"])
        assert vis["governance_decision"] == GovernanceDecision.DEMOTE.value
        assert vis["public_visibility"] == PublicVisibility.DEMOTED.value
        assert vis["hit_rule_id"] == demote_rid

        fold_rid = await _activate_wordlist_strategy(
            client, action="fold", wordlist_key="review_words", name="cap24-fold"
        )
        submit2 = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": f"cap24-fold-{uuid.uuid4().hex[:6]}",
                "content": {"text": "please review_me here", "images": [], "metadata": {}},
                "context": {"user_id": "u-fold"},
            },
        )
        vis2 = await _wait_governance(client, submit2.json()["content_id"])
        assert vis2["governance_decision"] == GovernanceDecision.FOLD.value
        assert vis2["public_visibility"] == PublicVisibility.FOLDED.value
        assert vis2["hit_rule_id"] == fold_rid

    @pytest.mark.asyncio
    async def test_notify_webhook_on_disposition(self, client):
        await _bootstrap(client)
        store = get_memory_webhook_store()
        await client.post(
            "/v1/webhooks/subscriptions",
            json={
                "app_id": APP,
                "url": "memory://cap24-notify",
                "secret": "test-secret",
                "events": ["content.disposition_notify"],
            },
        )
        await _activate_wordlist_strategy(
            client,
            action="block",
            wordlist_key="block_words",
            name="cap24-notify",
            notify=True,
        )
        await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": f"cap24-n-{uuid.uuid4().hex[:6]}",
                "content": {"text": "blockedword again", "images": [], "metadata": {}},
                "context": {"user_id": "u-n"},
            },
        )
        for _ in range(50):
            if any(e["payload"]["event_type"] == "content.disposition_notify" for e in store.captured_events):
                break
            await asyncio.sleep(0.02)
        assert any(e["payload"]["event_type"] == "content.disposition_notify" for e in store.captured_events)

    @pytest.mark.asyncio
    async def test_strategy_impact_endpoints(self, client):
        await _bootstrap(client)
        rule_id = await _activate_wordlist_strategy(
            client, action="block", wordlist_key="block_words", name="cap24-impact"
        )
        cid = (
            await client.post(
                "/v1/content/submit",
                json={
                    "request_id": str(uuid.uuid4()),
                    "app_id": APP,
                    "scene": "post",
                    "biz_content_id": f"cap24-i-{uuid.uuid4().hex[:6]}",
                    "content": {"text": "blockedword impact", "images": [], "metadata": {}},
                    "context": {"user_id": "u-i"},
                },
            )
        ).json()["content_id"]
        await _wait_governance(client, cid)

        strategies = await client.get(f"/v1/strategies?app_id={APP}")
        strat = next(s for s in strategies.json()["items"] if s["name"] == "cap24-impact")

        detail = await client.get(f"/v1/strategies/{strat['id']}/impact?app_id={APP}")
        assert detail.status_code == 200
        assert detail.json()["hit_count"] >= 1
        assert rule_id in detail.json()["rule_ids"]

        listing = await client.get(f"/v1/dashboard/strategies?app_id={APP}")
        assert listing.status_code == 200
        row = next(i for i in listing.json()["items"] if i["strategy_id"] == strat["id"])
        assert row["hit_count"] >= 1
