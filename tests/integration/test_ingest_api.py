import uuid

import pytest


def _payload(scene: str = "post", biz_id: str | None = None):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": "app_demo",
        "scene": scene,
        "biz_content_id": biz_id or str(uuid.uuid4()),
        "content": {"text": "hello", "images": [], "metadata": {}},
        "context": {"user_id": "u1"},
    }


class TestStorageInfo:
    @pytest.mark.asyncio
    async def test_storage_info(self, client):
        resp = await client.get("/v1/system/storage")
        assert resp.status_code == 200
        assert resp.json()["storage_backend"] == "memory"
