import asyncio
import sqlite3
import uuid

import pytest
from httpx import ASGITransport, AsyncClient

from cgrc.core.config import reset_settings_cache
from cgrc.db.migrate import list_missing_schema_columns_sync
from cgrc.db.session import close_db, ensure_schema_patches, get_engine, init_db, reset_db_runtime
from cgrc.services.content_store import get_memory_store


@pytest.fixture
def sqlite_db_env(monkeypatch, tmp_path):
    db_file = tmp_path / "persist-test.db"
    monkeypatch.setenv("CGRC_STORAGE__BACKEND", "database")
    monkeypatch.setenv("CGRC_DATABASE__URL", f"sqlite+aiosqlite:///{db_file}")
    reset_settings_cache()
    reset_db_runtime()
    get_memory_store().clear()
    yield db_file
    reset_settings_cache()
    reset_db_runtime()


@pytest.fixture
async def db_client(sqlite_db_env):
    from cgrc.main import app

    reset_db_runtime()
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    await close_db()
    reset_db_runtime()


async def _wait_completed(client, content_id: str) -> dict:
    for _ in range(50):
        r = await client.get(f"/v1/content/{content_id}/visibility")
        data = r.json()
        if data.get("governance_status") == "completed":
            return data
        await asyncio.sleep(0.02)
    return (await client.get(f"/v1/content/{content_id}/visibility")).json()


@pytest.mark.asyncio
async def test_schema_patches_backfill_legacy_governance_standards(sqlite_db_env):
    """CAP-28: ORM expects successor_standard_key; legacy SQLite must auto-migrate."""
    conn = sqlite3.connect(sqlite_db_env)
    conn.execute(
        """
        CREATE TABLE governance_standards (
            id VARCHAR(36) PRIMARY KEY,
            app_id VARCHAR(64) NOT NULL,
            standard_key VARCHAR(64) NOT NULL,
            title VARCHAR(256) NOT NULL,
            domain VARCHAR(32) NOT NULL,
            category VARCHAR(32) NOT NULL,
            status VARCHAR(32) NOT NULL,
            owner_id VARCHAR(64),
            owner_name VARCHAR(128),
            business_owner VARCHAR(128),
            business_contacts_json TEXT NOT NULL DEFAULT '[]',
            policy_bundle VARCHAR(64),
            related_modules_json TEXT NOT NULL DEFAULT '[]',
            tags_json TEXT NOT NULL DEFAULT '[]',
            next_review_date DATE,
            current_version_no INTEGER NOT NULL DEFAULT 1,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME
        )
        """
    )
    conn.commit()
    conn.close()

    reset_db_runtime()
    added = await ensure_schema_patches()
    assert ("governance_standards", "successor_standard_key") in added

    async with get_engine().connect() as sa_conn:
        missing = await sa_conn.run_sync(list_missing_schema_columns_sync)
    assert ("governance_standards", "successor_standard_key") not in missing
    await close_db()
    reset_db_runtime()


@pytest.mark.asyncio
async def test_sqlite_persistence_survives_restart(db_client, sqlite_db_env):
    payload = {
        "request_id": str(uuid.uuid4()),
        "app_id": "app_demo",
        "scene": "post",
        "biz_content_id": "persist-001",
        "content": {"text": "persist me", "images": [], "metadata": {}},
        "context": {"user_id": "u1"},
    }
    r1 = await db_client.post("/v1/content/submit", json=payload)
    assert r1.status_code == 200
    assert r1.json()["storage"] == "database"
    content_id = r1.json()["content_id"]
    final = await _wait_completed(db_client, content_id)
    assert final["governance_decision"] == "pass"
    assert final["public_visibility"] == "visible"

    await close_db()
    reset_db_runtime()
    reset_settings_cache()

    from cgrc.main import app

    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client2:
        r2 = await client2.get(f"/v1/content/{content_id}/visibility")
        assert r2.status_code == 200
        assert r2.json()["public_visibility"] == "visible"
        assert r2.json()["governance_decision"] == "pass"
        assert r2.json()["governance_status"] == "completed"
    await close_db()
    reset_db_runtime()
