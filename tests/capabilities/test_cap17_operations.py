"""CAP-17 运营闭环 — 验收测试"""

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
                }
            ]
        },
    )


def _hdr(reviewer_id: str = ADMIN) -> dict[str, str]:
    return {"X-Operator-Id": reviewer_id}


class TestCap17Operations:
    @pytest.mark.asyncio
    async def test_integration_webhook_sync(self, client):
        await _bootstrap(client)
        create = await client.post(
            "/v1/admin/apps",
            headers=_hdr(),
            json={
                "app_key": "app_hook",
                "display_name": "Hook App",
                "products": [{"product_key": "feed", "display_name": "Feed", "scenes": ["post"], "enabled": True}],
            },
        )
        assert create.status_code == 200
        app_id = create.json()["id"]

        upd = await client.put(
            f"/v1/admin/apps/{app_id}",
            headers=_hdr(),
            json={
                "integration": {
                    "webhook_url": "memory://cap17-hook",
                    "webhook_secret": "sec-cap17",
                    "callback_events": ["content.governance_completed", "appeal.status_changed"],
                }
            },
        )
        assert upd.status_code == 200

        subs = await client.get("/v1/webhooks/subscriptions?app_id=app_hook")
        assert subs.status_code == 200
        items = subs.json()["items"]
        assert len(items) >= 1
        assert any(s["url"] == "memory://cap17-hook" for s in items)
        matched = next(s for s in items if s["url"] == "memory://cap17-hook")
        assert "appeal.status_changed" in matched["events"]

    @pytest.mark.asyncio
    async def test_appeal_audit_after_claim_and_decide(self, client):
        await _bootstrap(client)
        apply_resp = await client.post(
            "/v1/user/u-cap17/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        penalty_id = apply_resp.json()["id"]
        appeal = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-cap17",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "Please review my penalty appeal carefully, I think this was unfair.",
            },
        )
        assert appeal.status_code == 200
        appeal_id = appeal.json()["id"]
        assert appeal.json()["status"] == "pending_human"

        claim = await client.post(f"/v1/appeals/{appeal_id}/claim", json={"reviewer_id": "reviewer-1"})
        assert claim.status_code == 200

        decide = await client.post(
            f"/v1/appeals/{appeal_id}/decide",
            json={"reviewer_id": "reviewer-1", "decision": "reject", "note": "no"},
        )
        assert decide.status_code == 200

        logs = await client.get(f"/v1/admin/audit-logs?app_id={APP}&entity_type=appeal", headers=_hdr())
        assert logs.status_code == 200
        actions = {i["action"] for i in logs.json()["items"]}
        assert "appeal_claim" in actions
        assert "appeal_decide" in actions
