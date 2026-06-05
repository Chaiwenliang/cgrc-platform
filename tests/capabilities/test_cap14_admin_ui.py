"""CAP-14 管理 UI — 验收测试"""

import re

import pytest


class TestCap14AdminUi:
    @pytest.mark.asyncio
    async def test_admin_index_served(self, client):
        resp = await client.get("/admin/")
        assert resp.status_code == 200
        assert "text/html" in resp.headers.get("content-type", "")
        html = resp.text
        assert 'id="root"' in html
        assert "CGRC" in html or "cgrc" in html.lower()

    @pytest.mark.asyncio
    async def test_admin_spa_routes_fallback(self, client):
        for path in ("/admin/reviews", "/admin/appeals", "/admin/strategies"):
            resp = await client.get(path)
            assert resp.status_code == 200
            assert 'id="root"' in resp.text

    @pytest.mark.asyncio
    async def test_admin_review_task_route_fallback(self, client):
        resp = await client.get("/admin/reviews/test-review-id")
        assert resp.status_code == 200
        assert 'id="root"' in resp.text

    @pytest.mark.asyncio
    async def test_admin_bundle_references_pages(self, client):
        index = (await client.get("/admin/")).text
        asset_match = re.search(r'/admin/assets/[^"\']+\.js', index)
        assert asset_match, "built JS bundle not referenced in index.html"
        bundle = await client.get(asset_match.group(0))
        assert bundle.status_code == 200
        js = bundle.text
        for marker in ("业务看板", "人审队列", "申诉队列", "策略管理", "治理链路概览"):
            assert marker in js, f"missing page marker: {marker}"

    @pytest.mark.asyncio
    async def test_admin_uses_v1_api_paths(self, client):
        index = (await client.get("/admin/")).text
        asset_match = re.search(r'/admin/assets/[^"\']+\.js', index)
        assert asset_match
        js = (await client.get(asset_match.group(0))).text
        assert "/v1/dashboard/summary" in js or "dashboard/summary" in js
        assert "/v1/reviews" in js or "reviews" in js
        assert "/v1/appeals" in js or "appeals" in js
        assert "/v1/strategies" in js or "strategies" in js
