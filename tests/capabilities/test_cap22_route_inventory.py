"""CAP-22 关键路由注册检查 — 防止运行中服务与代码不一致"""

import pytest
from httpx import ASGITransport, AsyncClient


REQUIRED_PATHS = [
    "/v1/admin/wordlists",
    "/v1/admin/wordlists/seed-demo",
    "/v1/admin/queues/seed-demo-review",
    "/v1/strategies/build-config",
    "/v1/dashboard/content/{content_id}/trace",
    "/v1/dashboard/wordlists",
    "/v1/dashboard/strategies",
    "/v1/strategies/{strategy_id}/impact",
    "/v1/reviews/queues/overview",
    "/v1/appeals/queues/overview",
]


@pytest.mark.asyncio
async def test_openapi_includes_recent_admin_routes():
    from cgrc.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/openapi.json")
    assert resp.status_code == 200
    paths = set(resp.json().get("paths", {}).keys())
    missing = [p for p in REQUIRED_PATHS if p not in paths]
    assert not missing, f"missing openapi paths: {missing}"
