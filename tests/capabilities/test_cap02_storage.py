"""CAP-02 存储与配置 — 验收测试（合并已有集成测试）"""

import pytest

from cgrc.core.config import StorageBackend, get_settings, reset_settings_cache


class TestCap02StorageConfig:
    def test_yaml_and_env_config(self, monkeypatch):
        monkeypatch.setenv("CGRC_STORAGE__BACKEND", "memory")
        reset_settings_cache()
        assert get_settings().storage.backend == StorageBackend.MEMORY

    @pytest.mark.asyncio
    async def test_system_storage_endpoint(self, client):
        resp = await client.get("/v1/system/storage")
        assert resp.status_code == 200
        body = resp.json()
        assert "storage_backend" in body
        assert "database_driver" in body
        assert body["config_source"] == "yaml+env"
