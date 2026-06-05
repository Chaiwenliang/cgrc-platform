"""CAP-10 申诉（独立队列 + 人机协同）— 验收测试"""

import asyncio
import uuid

import pytest

APP = "app_demo"


def _submit(text: str, user_id: str, biz_id: str):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": APP,
        "scene": "post",
        "biz_content_id": biz_id,
        "content": {"text": text, "images": [], "metadata": {}},
        "context": {"user_id": user_id},
    }


async def _wait_governance(client, content_id: str) -> dict:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        data = r.json()
        if data.get("governance_status") == "completed":
            return data
        await asyncio.sleep(0.02)
    return (await client.get(f"/v1/content/{content_id}/visibility")).json()


class TestCap10Appeals:
    @pytest.mark.asyncio
    async def test_penalty_appeal_auto_rejected(self, client):
        apply_resp = await client.post(
            "/v1/user/u-auto/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        penalty_id = apply_resp.json()["id"]
        appeal = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-auto",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "bad",
            },
        )
        assert appeal.status_code == 200
        data = appeal.json()
        assert data["status"] == "rejected"
        assert data["machine_route"] == "auto_reject"
        assert data["machine_confidence"] >= 0.95

        penalties = await client.get(f"/v1/user/u-auto/penalties?app_id={APP}")
        assert penalties.json()["items"][0]["status"] == "active"

    @pytest.mark.asyncio
    async def test_penalty_appeal_pending_human_and_restrictions_hold(self, client):
        apply_resp = await client.post(
            "/v1/user/u-hold/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        penalty_id = apply_resp.json()["id"]
        appeal = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-hold",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "I believe this mute was a mistake because my comment was taken out of context.",
            },
        )
        assert appeal.status_code == 200
        data = appeal.json()
        assert data["status"] == "pending_human"
        assert data["machine_route"] == "human_required"

        restrictions = await client.get(f"/v1/user/u-hold/restrictions?app_id={APP}")
        assert restrictions.json()["can_comment"] is False
        assert restrictions.json()["appealing"] is True

        submit = await client.post(
            "/v1/content/submit",
            json={**_submit("hello", "u-hold", "cap10-hold"), "scene": "comment"},
        )
        assert submit.status_code == 403

    @pytest.mark.asyncio
    async def test_approve_penalty_appeal_revokes_penalty(self, client):
        apply_resp = await client.post(
            "/v1/user/u-win/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        penalty_id = apply_resp.json()["id"]
        appeal = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-win",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "Please review this mute; the comment was appropriate in context.",
            },
        )
        appeal_id = appeal.json()["id"]
        decide = await client.post(
            f"/v1/appeals/{appeal_id}/decide",
            json={"reviewer_id": "appeal-reviewer-1", "decision": "approve"},
        )
        assert decide.status_code == 200
        assert decide.json()["penalty_status"] == "revoked"

        restrictions = await client.get(f"/v1/user/u-win/restrictions?app_id={APP}")
        assert restrictions.json()["can_comment"] is True

    @pytest.mark.asyncio
    async def test_reject_penalty_appeal_restores_active(self, client):
        apply_resp = await client.post(
            "/v1/user/u-lose/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        penalty_id = apply_resp.json()["id"]
        appeal = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-lose",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "Please review this mute; I think the decision was too harsh.",
            },
        )
        appeal_id = appeal.json()["id"]
        decide = await client.post(
            f"/v1/appeals/{appeal_id}/decide",
            json={"reviewer_id": "appeal-reviewer-2", "decision": "reject"},
        )
        assert decide.status_code == 200
        assert decide.json()["penalty_status"] == "active"
        restrictions = await client.get(f"/v1/user/u-lose/restrictions?app_id={APP}")
        assert restrictions.json()["can_comment"] is False

    @pytest.mark.asyncio
    async def test_content_appeal_approve_restores_visibility(self, client):
        submit = await client.post(
            "/v1/content/submit",
            json=_submit("buy spam now", "u-content", "cap10-content"),
        )
        cid = submit.json()["content_id"]
        final = await _wait_governance(client, cid)
        assert final["governance_decision"] == "block"

        appeal = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-content",
                "appeal_type": "content",
                "target_id": cid,
                "reason": "The word spam was used in a non-promotional educational context.",
            },
        )
        assert appeal.status_code == 200
        assert appeal.json()["status"] == "pending_human"
        appeal_id = appeal.json()["id"]

        decide = await client.post(
            f"/v1/appeals/{appeal_id}/decide",
            json={"reviewer_id": "appeal-reviewer-3", "decision": "approve"},
        )
        assert decide.status_code == 200
        assert decide.json()["governance_decision"] == "pass"
        assert decide.json()["public_visibility"] == "visible"

        vis = await client.get(f"/v1/content/{cid}/visibility")
        assert vis.json()["governance_decision"] == "pass"
        assert vis.json()["public_visibility"] == "visible"

    @pytest.mark.asyncio
    async def test_duplicate_open_appeal_rejected(self, client):
        apply_resp = await client.post(
            "/v1/user/u-dup/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        penalty_id = apply_resp.json()["id"]
        first = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-dup",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "Please review this mute; I disagree with the enforcement action.",
            },
        )
        assert first.status_code == 200
        second = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-dup",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "Another appeal attempt for the same penalty.",
            },
        )
        assert second.status_code == 409

    @pytest.mark.asyncio
    async def test_appeal_queue_list_and_claim(self, client):
        apply_resp = await client.post(
            "/v1/user/u-queue/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        penalty_id = apply_resp.json()["id"]
        created = await client.post(
            "/v1/appeals",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "user_id": "u-queue",
                "appeal_type": "penalty",
                "target_id": penalty_id,
                "reason": "Please review this mute; the context was missing from the report.",
            },
        )
        appeal_id = created.json()["id"]
        listed = await client.get(f"/v1/appeals?app_id={APP}&status=pending_human")
        assert any(i["id"] == appeal_id for i in listed.json()["items"])

        claim = await client.post(
            f"/v1/appeals/{appeal_id}/claim",
            json={"reviewer_id": "appeal-reviewer-4"},
        )
        assert claim.status_code == 200
        assert claim.json()["assignee_id"] == "appeal-reviewer-4"
