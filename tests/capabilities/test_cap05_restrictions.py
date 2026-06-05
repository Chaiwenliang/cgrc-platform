"""CAP-05 用户限制与处罚 — 验收测试"""

import uuid

import pytest


APP = "app_demo"


def _submit(user_id: str, scene: str = "post"):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": APP,
        "scene": scene,
        "biz_content_id": str(uuid.uuid4()),
        "content": {"text": "hello", "images": [], "metadata": {}},
        "context": {"user_id": user_id},
    }


class TestCap05Restrictions:
    @pytest.mark.asyncio
    async def test_apply_mute_blocks_comment(self, client):
        await client.post(
            f"/v1/user/u-mute/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "spam"},
        )
        restrictions = await client.get(f"/v1/user/u-mute/restrictions?app_id={APP}")
        assert restrictions.json()["can_comment"] is False
        assert restrictions.json()["can_post"] is True

        resp = await client.post("/v1/content/submit", json=_submit("u-mute", "comment"))
        assert resp.status_code == 403
        assert resp.json()["detail"]["code"] == "mute"

    @pytest.mark.asyncio
    async def test_post_ban_blocks_post_and_comment(self, client):
        await client.post(
            f"/v1/user/u-ban/penalties",
            json={"app_id": APP, "action": "post_ban", "reason_code": "violation"},
        )
        r1 = await client.post("/v1/content/submit", json=_submit("u-ban", "post"))
        assert r1.status_code == 403
        r2 = await client.post("/v1/content/submit", json=_submit("u-ban", "comment"))
        assert r2.status_code == 403
        r3 = await client.post("/v1/content/submit", json=_submit("u-ban", "ad"))
        assert r3.status_code == 200

    @pytest.mark.asyncio
    async def test_revoke_penalty_restores_submit(self, client):
        apply_resp = await client.post(
            "/v1/user/u-revoke/penalties",
            json={"app_id": APP, "action": "mute", "reason_code": "test"},
        )
        penalty_id = apply_resp.json()["id"]
        assert (await client.post("/v1/content/submit", json=_submit("u-revoke", "comment"))).status_code == 403

        del_resp = await client.delete(f"/v1/user/u-revoke/penalties/{penalty_id}")
        assert del_resp.status_code == 200

        ok = await client.post("/v1/content/submit", json=_submit("u-revoke", "comment"))
        assert ok.status_code == 200

    @pytest.mark.asyncio
    async def test_list_penalties(self, client):
        await client.post(
            "/v1/user/u-list/penalties",
            json={"app_id": APP, "action": "warn", "reason_code": "notice"},
        )
        resp = await client.get(f"/v1/user/u-list/penalties?app_id={APP}")
        assert resp.status_code == 200
        assert len(resp.json()["items"]) >= 1

    @pytest.mark.asyncio
    async def test_login_ban_blocks_all_scenes(self, client):
        await client.post(
            "/v1/user/u-login/penalties",
            json={"app_id": APP, "action": "login_ban", "reason_code": "fraud"},
        )
        for scene in ("post", "comment", "ad"):
            resp = await client.post("/v1/content/submit", json=_submit("u-login", scene))
            assert resp.status_code == 403
            assert resp.json()["detail"]["code"] == "login_ban"
