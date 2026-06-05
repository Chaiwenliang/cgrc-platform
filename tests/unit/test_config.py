import os
from pathlib import Path

import pytest

from cgrc.core.config import StorageBackend, reset_settings_cache, get_settings


class TestConfig:
    def test_env_overrides_yaml(self, monkeypatch):
        monkeypatch.setenv("CGRC_STORAGE__BACKEND", "memory")
        reset_settings_cache()
        assert get_settings().storage.backend == StorageBackend.MEMORY

    def test_sqlite_url_resolved(self, monkeypatch, tmp_path):
        monkeypatch.delenv("CGRC_DATABASE__URL", raising=False)
        monkeypatch.setenv("CGRC_DATABASE__PATH", str(tmp_path / "test.db"))
        monkeypatch.setenv("CGRC_DATABASE__DRIVER", "sqlite")
        reset_settings_cache()
        url = get_settings().database.resolved_url()
        assert url.startswith("sqlite+aiosqlite:///")
        assert (tmp_path / "test.db").parent.exists()
