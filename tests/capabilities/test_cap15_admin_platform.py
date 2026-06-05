"""CAP-15 接入管理 / 用户权限 / 看板下钻 — 验收测试"""

import asyncio
import uuid

import pytest

APP = "app_demo"
PLATFORM_ADMIN = "platform-admin"
SAMPLE_PRODUCTS = [
    {"product_key": "feed", "display_name": "信息流", "scenes": ["post"], "enabled": True},
]


async def _bootstrap_platform_admin(client):
    await client.post(
        "/v1/admin/reviewers/batch",
        json={
            "items": [
                {
                    "reviewer_id": PLATFORM_ADMIN,
                    "display_name": "平台管理员",
                    "role": "platform_admin",
                    "app_ids": [],
                }
            ]
        },
    )


def _admin_headers(reviewer_id: str = PLATFORM_ADMIN) -> dict[str, str]:
    return {"X-Operator-Id": reviewer_id}


async def _wait_governance(client, content_id: str) -> None:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        if r.json().get("governance_status") == "completed":
            return
        await asyncio.sleep(0.02)


class TestCap15AdminPlatform:
    @pytest.mark.asyncio
    async def test_permissions_catalog(self, client):
        resp = await client.get("/v1/admin/permissions/catalog")
        assert resp.status_code == 200
        keys = {i["key"] for i in resp.json()["items"]}
        assert "manage_users" in keys
        assert "manage_apps" in keys

    @pytest.mark.asyncio
    async def test_create_and_list_managed_apps(self, client):
        await _bootstrap_platform_admin(client)
        created = await client.post(
            "/v1/admin/apps",
            headers=_admin_headers(),
            json={
                "app_key": "app_demo",
                "display_name": "Demo 应用",
                "description": "测试接入",
                "products": SAMPLE_PRODUCTS,
            },
        )
        assert created.status_code == 200
        assert created.json()["products"][0]["product_key"] == "feed"

        listed = await client.get("/v1/admin/apps", headers=_admin_headers())
        assert any(i["app_key"] == "app_demo" for i in listed.json()["items"])

    @pytest.mark.asyncio
    async def test_business_admin_can_onboard_own_app(self, client):
        await _bootstrap_platform_admin(client)
        await client.post(
            "/v1/admin/reviewers/batch",
            headers=_admin_headers(),
            json={
                "items": [
                    {
                        "reviewer_id": "biz-owner",
                        "display_name": "业务负责人",
                        "role": "app_admin",
                        "app_ids": [],
                    }
                ]
            },
        )
        created = await client.post(
            "/v1/admin/apps",
            headers=_admin_headers("biz-owner"),
            json={
                "app_key": "app_live",
                "display_name": "直播 App",
                "products": [
                    {"product_key": "live_feed", "display_name": "直播动态", "scenes": ["post", "comment"]},
                ],
            },
        )
        assert created.status_code == 200
        me = await client.get("/v1/admin/me", headers=_admin_headers("biz-owner"))
        assert "app_live" in me.json()["app_ids"]
        assert me.json()["permission_flags"]["manage_apps"] is True

    @pytest.mark.asyncio
    async def test_batch_import_reviewers(self, client):
        await _bootstrap_platform_admin(client)
        await client.post(
            "/v1/admin/apps",
            headers=_admin_headers(),
            json={"app_key": "app_demo", "display_name": "Demo", "products": SAMPLE_PRODUCTS},
        )
        batch = await client.post(
            "/v1/admin/reviewers/batch",
            headers=_admin_headers(),
            json={
                "items": [
                    {"reviewer_id": "reviewer-1", "display_name": "审核员甲", "role": "reviewer", "app_ids": ["app_demo"]},
                    {"reviewer_id": "reviewer-2", "display_name": "审核员乙", "role": "reviewer", "app_ids": ["app_demo"]},
                ]
            },
        )
        assert batch.status_code == 200
        assert batch.json()["created"] == 2

    @pytest.mark.asyncio
    async def test_reviewer_has_limited_permissions(self, client):
        await _bootstrap_platform_admin(client)
        await client.post(
            "/v1/admin/reviewers/batch",
            headers=_admin_headers(),
            json={
                "items": [{"reviewer_id": "r-only", "display_name": "审核员", "role": "reviewer", "app_ids": ["app_demo"]}]
            },
        )
        me = await client.get("/v1/admin/me", headers=_admin_headers("r-only"))
        flags = me.json()["permission_flags"]
        assert flags["manage_reviews"] is True
        assert flags["manage_users"] is False
        assert flags["manage_apps"] is False

    @pytest.mark.asyncio
    async def test_content_drilldown_with_filters(self, client):
        await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": "cap15-drill-pass",
                "content": {"text": "hello normal post", "images": [], "metadata": {}},
                "context": {"user_id": "u1"},
            },
        )
        submit2 = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": "cap15-drill-review",
                "content": {"text": "looks suspect to me", "images": [], "metadata": {}},
                "context": {"user_id": "u2"},
            },
        )
        await _wait_governance(client, submit2.json()["content_id"])

        review_resp = await client.get(f"/v1/dashboard/content?app_id={APP}&governance_decision=review")
        items = review_resp.json()["items"]
        assert len(items) >= 1
        assert all(i["governance_decision"] == "review" for i in items)

    @pytest.mark.asyncio
    async def test_dashboard_summary_has_percentages(self, client):
        await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": "cap15-pct",
                "content": {"text": "plain text ok", "images": [], "metadata": {}},
                "context": {"user_id": "u1"},
            },
        )
        resp = await client.get(f"/v1/dashboard/summary?app_id={APP}")
        by_decision = resp.json()["content"]["by_decision"]
        assert "counts" in by_decision
        assert "percentages" in by_decision
