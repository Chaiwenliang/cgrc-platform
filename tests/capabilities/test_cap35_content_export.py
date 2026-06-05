"""内容明细 CSV 导出 — C 方案"""

import pytest

APP = "app_demo"


@pytest.mark.asyncio
async def test_content_export_csv(client):
    resp = await client.get(f"/v1/dashboard/content/export?app_id={APP}&limit=10")
    assert resp.status_code == 200
    assert "text/csv" in resp.headers.get("content-type", "")
    body = resp.text
    assert body.startswith("\ufeff") or "content_id" in body
    assert "content_id" in body
