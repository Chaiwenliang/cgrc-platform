"""CAP-09 人工审核（独立队列）— 验收测试"""

import asyncio
import uuid

import pytest

APP = "app_demo"


def _submit(text: str, user_id: str = "u1", biz_id: str | None = None):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": APP,
        "scene": "post",
        "biz_content_id": biz_id or str(uuid.uuid4()),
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


async def _wait_review_task(client, content_id: str) -> dict:
    for _ in range(50):
        r = await client.get(f"/v1/reviews?app_id={APP}&status=pending")
        items = [i for i in r.json()["items"] if i["content_id"] == content_id]
        if items:
            return items[0]
        await asyncio.sleep(0.02)
    r = await client.get(f"/v1/reviews?app_id={APP}&status=pending")
    items = [i for i in r.json()["items"] if i["content_id"] == content_id]
    return items[0] if items else {}


class TestCap09HumanReview:
    @pytest.mark.asyncio
    async def test_get_review_includes_content_snapshot(self, client):
        resp = await client.post(
            "/v1/content/submit",
            json={**_submit("looks suspect comment", biz_id="cap09-snapshot"), "scene": "comment"},
        )
        cid = resp.json()["content_id"]
        final = await _wait_governance(client, cid)
        assert final["governance_decision"] == "review"
        task = await _wait_review_task(client, cid)
        assert task.get("id")
        detail = await client.get(f"/v1/reviews/{task['id']}")
        assert detail.status_code == 200
        snap = detail.json().get("content_snapshot") or {}
        assert "suspect comment" in (snap.get("text") or snap.get("text_preview") or "")
        hit_detail = snap.get("hit_detail") or {}
        assert hit_detail.get("hit_rule_id") == "R-review-suspect"
        assert hit_detail.get("match_source") == "keyword"
        assert hit_detail.get("match_key") == "suspect"
        assert "suspect" in (hit_detail.get("summary") or "")
        timeline = snap.get("governance_timeline") or []
        assert len(timeline) >= 3
        kinds = {e.get("kind") for e in timeline}
        assert "submit" in kinds
        assert "strategy" in kinds
        assert "review" in kinds

    @pytest.mark.asyncio
    async def test_comment_review_parent_context(self, client):
        parent = await client.post(
            "/v1/content/submit",
            json={
                **_submit("parent post body", biz_id="cap09-parent"),
                "scene": "post",
            },
        )
        assert parent.status_code == 200
        comment = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "comment",
                "biz_content_id": "cap09-comment-child",
                "content": {
                    "text": "looks suspect comment reply",
                    "images": [],
                    "metadata": {
                        "parent_biz_content_id": "cap09-parent",
                        "parent_scene": "post",
                    },
                },
                "context": {"user_id": "u1"},
            },
        )
        cid = comment.json()["content_id"]
        final = await _wait_governance(client, cid)
        assert final["governance_decision"] == "review"
        task = await _wait_review_task(client, cid)
        assert task.get("id")
        detail = await client.get(f"/v1/reviews/{task['id']}")
        parent_ctx = (detail.json().get("content_snapshot") or {}).get("parent_context") or {}
        assert parent_ctx.get("biz_content_id") == "cap09-parent"
        assert "parent post" in (parent_ctx.get("text_preview") or "")
        assert parent_ctx.get("author_user_id")
        snap = detail.json().get("content_snapshot") or {}
        assert snap.get("created_at")
        assert (snap.get("author_profile") or {}).get("user_id") == "u1"
        assert "risk_level" in (snap.get("author_profile") or {})

    @pytest.mark.asyncio
    async def test_comment_review_author_assessment(self, client):
        await client.post(
            "/v1/user/u-risk/tags",
            json={"app_id": APP, "tag_code": "new_account", "source": "manual"},
        )
        parent = await client.post(
            "/v1/content/submit",
            json={
                **_submit("parent for assessment", biz_id="cap09-assess-parent"),
                "scene": "post",
            },
        )
        assert parent.status_code == 200
        comment = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "comment",
                "biz_content_id": "cap09-assess-comment",
                "content": {
                    "text": "looks suspect comment with profile",
                    "images": [],
                    "metadata": {
                        "parent_biz_content_id": "cap09-assess-parent",
                        "parent_scene": "post",
                        "user_profile": {
                            "account_age_days": 3,
                            "followers": 5,
                            "violation_count": 2,
                            "recent_report_count": 4,
                        },
                    },
                },
                "context": {
                    "user_id": "u-risk",
                    "user_profile": {
                        "account_age_days": 3,
                        "followers": 5,
                        "violation_count": 2,
                        "recent_report_count": 4,
                    },
                },
            },
        )
        cid = comment.json()["content_id"]
        await _wait_governance(client, cid)
        task = await _wait_review_task(client, cid)
        detail = await client.get(f"/v1/reviews/{task['id']}")
        profile = (detail.json().get("content_snapshot") or {}).get("author_profile") or {}
        assert profile.get("user_id") == "u-risk"
        assert "new_account" in (profile.get("tags") or [])
        assert profile.get("profile", {}).get("violation_count") == 2
        assert profile.get("parent_author_relation") == "different_author"
        assert profile.get("risk_hints")

    @pytest.mark.asyncio
    async def test_review_decision_enqueues_task(self, client):
        resp = await client.post(
            "/v1/content/submit",
            json=_submit("looks suspect to me", biz_id="cap09-enqueue"),
        )
        cid = resp.json()["content_id"]
        final = await _wait_governance(client, cid)
        assert final["governance_decision"] == "review"
        assert final["public_visibility"] == "hidden"

        task = await _wait_review_task(client, cid)
        assert task["status"] == "pending"
        assert task["hit_rule_id"] == "R-review-suspect"
        assert task["policy_bundle"] == "default"

    @pytest.mark.asyncio
    async def test_approve_review_makes_content_visible(self, client):
        resp = await client.post(
            "/v1/content/submit",
            json=_submit("looks suspect to me", biz_id="cap09-approve"),
        )
        cid = resp.json()["content_id"]
        await _wait_governance(client, cid)
        task = await _wait_review_task(client, cid)

        claim = await client.post(
            f"/v1/reviews/{task['id']}/claim",
            json={"reviewer_id": "reviewer-1"},
        )
        assert claim.status_code == 200
        assert claim.json()["status"] == "in_progress"

        decide = await client.post(
            f"/v1/reviews/{task['id']}/decide",
            json={"reviewer_id": "reviewer-1", "decision": "approve", "note": "ok"},
        )
        assert decide.status_code == 200
        data = decide.json()
        assert data["status"] == "approved"
        assert data["governance_decision"] == "pass"
        assert data["public_visibility"] == "visible"
        assert data["exposure_tier"] == "L1_cold"
        assert data["exposure_weight"] == 0.3

        vis = await client.get(f"/v1/content/{cid}/visibility")
        assert vis.json()["governance_decision"] == "pass"
        assert vis.json()["public_visibility"] == "visible"

    @pytest.mark.asyncio
    async def test_reject_review_blocks_content(self, client):
        resp = await client.post(
            "/v1/content/submit",
            json=_submit("looks suspect to me", biz_id="cap09-reject"),
        )
        cid = resp.json()["content_id"]
        await _wait_governance(client, cid)
        task = await _wait_review_task(client, cid)

        decide = await client.post(
            f"/v1/reviews/{task['id']}/decide",
            json={"reviewer_id": "reviewer-2", "decision": "reject"},
        )
        assert decide.status_code == 200
        assert decide.json()["governance_decision"] == "block"
        assert decide.json()["public_visibility"] == "hidden"
        assert decide.json()["exposure_tier"] == "L0_zero"

    @pytest.mark.asyncio
    async def test_pass_content_not_in_review_queue(self, client):
        resp = await client.post(
            "/v1/content/submit",
            json=_submit("hello world", biz_id="cap09-no-queue"),
        )
        cid = resp.json()["content_id"]
        await _wait_governance(client, cid)
        r = await client.get(f"/v1/reviews?app_id={APP}&status=pending")
        assert all(i["content_id"] != cid for i in r.json()["items"])

    @pytest.mark.asyncio
    async def test_double_decide_rejected(self, client):
        resp = await client.post(
            "/v1/content/submit",
            json=_submit("looks suspect to me", biz_id="cap09-double"),
        )
        cid = resp.json()["content_id"]
        await _wait_governance(client, cid)
        task = await _wait_review_task(client, cid)

        first = await client.post(
            f"/v1/reviews/{task['id']}/decide",
            json={"reviewer_id": "reviewer-3", "decision": "approve"},
        )
        assert first.status_code == 200
        second = await client.post(
            f"/v1/reviews/{task['id']}/decide",
            json={"reviewer_id": "reviewer-3", "decision": "reject"},
        )
        assert second.status_code == 409

    @pytest.mark.asyncio
    async def test_strict_bundle_review_in_queue(self, client):
        await client.post(
            "/v1/user/u-strict/tags",
            json={"app_id": APP, "tag_code": "high_risk", "source": "manual"},
        )
        resp = await client.post(
            "/v1/content/submit",
            json=_submit("hello world", user_id="u-strict", biz_id="cap09-strict"),
        )
        cid = resp.json()["content_id"]
        await _wait_governance(client, cid)
        task = await _wait_review_task(client, cid)
        assert task["policy_bundle"] == "strict"
        assert task["hit_rule_id"] == "R-strict-auto-review"
