"""CAP-28 治理标准 Wiki — 版本、责任人、会议纪要、需求效果"""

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


class TestCap28GovernanceStandards:
    @pytest.mark.asyncio
    async def test_standard_crud_version_activate_and_query(self, client):
        await _bootstrap(client)

        seed = await client.post(f"/v1/admin/standards/seed-demo?app_id={APP}", headers=_hdr())
        assert seed.status_code == 200
        assert seed.json()["created"] >= 1

        listed = await client.get(f"/v1/admin/standards?app_id={APP}&domain=content_safety", headers=_hdr())
        assert listed.status_code == 200
        items = listed.json()["items"]
        assert len(items) >= 1
        std_id = items[0]["id"]

        detail = await client.get(f"/v1/admin/standards/{std_id}", headers=_hdr())
        assert detail.status_code == 200
        body = detail.json()
        assert body["versions"]
        assert body["versions"][0]["meetings"] or body["versions"][0]["requirements"] or body["versions"][0]["rule_content"]

        updated = await client.put(
            f"/v1/admin/standards/{std_id}/versions/1",
            headers=_hdr(),
            json={"actual_effect_notes": "首月复盘：block 占比符合预期"},
        )
        assert updated.status_code == 200

        activated = await client.post(
            f"/v1/admin/standards/{std_id}/versions/1/activate",
            headers=_hdr(),
            json={"effective_from": "2025-06-01"},
        )
        assert activated.status_code == 200
        assert activated.json()["status"] == "active"
        assert activated.json()["versions"][-1]["status"] == "active"

        new_ver = await client.post(
            f"/v1/admin/standards/{std_id}/versions",
            headers=_hdr(),
            json={"change_summary": "v2 修订", "copy_from_version_no": 1},
        )
        assert new_ver.status_code == 200
        assert new_ver.json()["version_no"] == 2

        search = await client.get(
            f"/v1/admin/standards?app_id={APP}&q=拦截&business_owner=社区",
            headers=_hdr(),
        )
        assert search.status_code == 200
        assert search.json()["total"] >= 1

        by_status = await client.get(f"/v1/admin/standards?app_id={APP}&status=active", headers=_hdr())
        assert by_status.status_code == 200
        assert by_status.json()["total"] >= 1
        assert all(i["status"] == "active" for i in by_status.json()["items"])

        created = await client.post(
            "/v1/admin/standards",
            headers=_hdr(),
            json={
                "app_id": APP,
                "standard_key": "cap28_custom",
                "title": "CAP28 自定义标准",
                "domain": "general",
                "category": "checklist",
                "owner_name": "测试负责人",
                "business_owner": "测试业务方",
                "rule_content": "检查项 A/B/C",
                "meetings": [{"title": "确认会", "confirmed_by": ADMIN}],
                "requirements": [{"ref_code": "REQ-1", "title": "效果跟踪", "status": "tracking"}],
            },
        )
        assert created.status_code == 200
        assert created.json()["standard_key"] == "cap28_custom"

        deleted = await client.delete(f"/v1/admin/standards/{created.json()['id']}", headers=_hdr())
        assert deleted.status_code == 200

    @pytest.mark.asyncio
    async def test_submit_confirm_workflow_and_review_due(self, client):
        await _bootstrap(client)

        created = await client.post(
            "/v1/admin/standards",
            headers=_hdr(),
            json={
                "app_id": APP,
                "standard_key": "cap28_workflow",
                "title": "审批流测试标准",
                "domain": "general",
                "category": "policy",
                "rule_content": "测试规则",
                "next_review_date": "2025-06-01",
            },
        )
        assert created.status_code == 200
        std_id = created.json()["id"]

        submitted = await client.post(
            f"/v1/admin/standards/{std_id}/versions/1/submit",
            headers=_hdr(),
        )
        assert submitted.status_code == 200
        body = submitted.json()
        assert body["status"] == "pending_confirm"
        assert body["versions"][0]["status"] == "pending_confirm"

        due = await client.get(f"/v1/admin/standards/review-due?app_id={APP}&within_days=365", headers=_hdr())
        assert due.status_code == 200
        assert any(i["standard_key"] == "cap28_workflow" for i in due.json()["items"])

        activated = await client.post(
            f"/v1/admin/standards/{std_id}/versions/1/activate",
            headers=_hdr(),
            json={"effective_from": "2025-07-01"},
        )
        assert activated.status_code == 200
        assert activated.json()["status"] == "active"

        await client.delete(f"/v1/admin/standards/{std_id}", headers=_hdr())

    @pytest.mark.asyncio
    async def test_deprecate_standard(self, client):
        await _bootstrap(client)

        created = await client.post(
            "/v1/admin/standards",
            headers=_hdr(),
            json={
                "app_id": APP,
                "standard_key": "cap28_deprecate",
                "title": "废止测试标准",
                "domain": "general",
                "category": "policy",
                "rule_content": "待废止",
            },
        )
        assert created.status_code == 200
        std_id = created.json()["id"]

        activated = await client.post(
            f"/v1/admin/standards/{std_id}/versions/1/activate",
            headers=_hdr(),
            json={"effective_from": "2025-06-01"},
        )
        assert activated.status_code == 200

        deprecated = await client.put(
            f"/v1/admin/standards/{std_id}",
            headers=_hdr(),
            json={"status": "deprecated"},
        )
        assert deprecated.status_code == 200
        assert deprecated.json()["status"] == "deprecated"

        with_successor = await client.put(
            f"/v1/admin/standards/{std_id}",
            headers=_hdr(),
            json={"successor_standard_key": "cap28_audit"},
        )
        assert with_successor.status_code == 200
        assert with_successor.json()["successor_standard_key"] == "cap28_audit"

        await client.delete(f"/v1/admin/standards/{std_id}", headers=_hdr())

    @pytest.mark.asyncio
    async def test_standard_activity_audit_log(self, client):
        await _bootstrap(client)

        created = await client.post(
            "/v1/admin/standards",
            headers=_hdr(),
            json={
                "app_id": APP,
                "standard_key": "cap28_audit",
                "title": "审计测试标准",
                "domain": "general",
                "category": "policy",
                "rule_content": "审计规则",
            },
        )
        assert created.status_code == 200
        std_id = created.json()["id"]

        activity = await client.get(f"/v1/admin/standards/{std_id}/activity", headers=_hdr())
        assert activity.status_code == 200
        items = activity.json()["items"]
        assert any(i["action"] == "standard_create" for i in items)

        submitted = await client.post(
            f"/v1/admin/standards/{std_id}/versions/1/submit",
            headers=_hdr(),
        )
        assert submitted.status_code == 200

        activity2 = await client.get(f"/v1/admin/standards/{std_id}/activity", headers=_hdr())
        assert any(i["action"] == "standard_version_submit" for i in activity2.json()["items"])

        await client.delete(f"/v1/admin/standards/{std_id}", headers=_hdr())

    @pytest.mark.asyncio
    async def test_seed_demo_idempotent_with_repair(self, client):
        await _bootstrap(client)
        await client.post(
            "/v1/admin/apps",
            headers=_hdr(),
            json={
                "app_key": APP,
                "display_name": "Demo",
                "products": [{"product_key": "feed", "display_name": "信息流", "scenes": ["post"], "enabled": True}],
            },
        )
        first = await client.post(f"/v1/admin/standards/seed-demo?app_id={APP}&repair=true", headers=_hdr())
        assert first.status_code == 200
        assert first.json()["created"] >= 1
        assert first.json()["total"] >= 9

        second = await client.post(f"/v1/admin/standards/seed-demo?app_id={APP}&repair=true", headers=_hdr())
        assert second.status_code == 200
        body = second.json()
        assert body["created"] == 0
        assert body["skipped"] >= 9
        assert body["total"] >= 9
        assert body.get("message")

    @pytest.mark.asyncio
    async def test_standard_explicit_binding_fields(self, client):
        await _bootstrap(client)
        created = await client.post(
            "/v1/admin/standards",
            headers=_hdr(),
            json={
                "app_id": APP,
                "standard_key": "cap28_binding",
                "title": "绑定测试标准",
                "domain": "review_ops",
                "policy_bundle": "default",
                "bound_queue_keys": ["review_comment"],
                "bound_scenes": ["comment"],
            },
        )
        assert created.status_code == 200
        body = created.json()
        assert body["bound_queue_keys"] == ["review_comment"]
        assert body["bound_scenes"] == ["comment"]

        updated = await client.put(
            f"/v1/admin/standards/{body['id']}",
            headers=_hdr(),
            json={"bound_queue_keys": ["review_comment", "review_default"], "bound_scenes": ["comment", "post"]},
        )
        assert updated.status_code == 200
        assert updated.json()["bound_queue_keys"] == ["review_comment", "review_default"]
        assert set(updated.json()["bound_scenes"]) == {"comment", "post"}

    @pytest.mark.asyncio
    async def test_seed_demo_repairs_missing_bindings(self, client):
        await _bootstrap(client)
        await client.post(
            "/v1/admin/apps",
            headers=_hdr(),
            json={
                "app_key": APP,
                "display_name": "Demo",
                "products": [{"product_key": "feed", "display_name": "信息流", "scenes": ["post"], "enabled": True}],
            },
        )
        await client.post(f"/v1/admin/standards/seed-demo?app_id={APP}&repair=true", headers=_hdr())
        listed = await client.get(f"/v1/admin/standards?app_id={APP}", headers=_hdr())
        appeal = next(i for i in listed.json()["items"] if i["standard_key"] == "appeal_handling")
        std_id = appeal["id"]
        await client.put(
            f"/v1/admin/standards/{std_id}",
            headers=_hdr(),
            json={"bound_queue_keys": [], "bound_scenes": []},
        )
        repaired = await client.post(f"/v1/admin/standards/seed-demo?app_id={APP}&repair=true", headers=_hdr())
        assert repaired.status_code == 200
        assert repaired.json()["repaired"] >= 1
        again = await client.get(f"/v1/admin/standards/{std_id}", headers=_hdr())
        assert again.json()["bound_queue_keys"] == ["appeal_penalty", "appeal_content"]
