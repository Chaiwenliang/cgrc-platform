"""CAP-08 注册风控 — 验收测试"""

import uuid

import pytest

from cgrc.services.registration_registry import reset_registration_rules

APP = "app_demo"


def _check(**context):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": APP,
        "context": context,
    }


def _notify(user_id: str, decision: str = "allow", **context):
    return {
        "request_id": str(uuid.uuid4()),
        "app_id": APP,
        "user_id": user_id,
        "decision": decision,
        "context": context,
    }


@pytest.fixture(autouse=True)
def reset_rules():
    reset_registration_rules()
    yield
    reset_registration_rules()


class TestCap08Registration:
    @pytest.mark.asyncio
    async def test_clean_registration_allowed(self, client):
        resp = await client.post(
            "/v1/register/check",
            json=_check(ip="10.0.0.1", phone_hash="phone_ok", device_id="dev_ok"),
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["decision"] == "allow"
        assert data["hit_rule_id"] is None
        assert data["policy_bundle"] == "default"
        assert data["tags_on_notify"] == []

    @pytest.mark.asyncio
    async def test_blocked_ip_rejected(self, client):
        await client.post(
            "/v1/register/blocklist",
            json={"app_id": APP, "kind": "ip", "value": "192.168.1.99", "reason": "abuse"},
        )
        resp = await client.post("/v1/register/check", json=_check(ip="192.168.1.99"))
        assert resp.status_code == 200
        data = resp.json()
        assert data["decision"] == "block"
        assert data["hit_rule_id"] == "R-reg-block-ip"

    @pytest.mark.asyncio
    async def test_blocked_phone_rejected(self, client):
        await client.post(
            "/v1/register/blocklist",
            json={"app_id": APP, "kind": "phone_hash", "value": "bad_phone_hash"},
        )
        resp = await client.post("/v1/register/check", json=_check(phone_hash="bad_phone_hash"))
        assert resp.json()["decision"] == "block"
        assert resp.json()["hit_rule_id"] == "R-reg-block-phone"

    @pytest.mark.asyncio
    async def test_ip_rate_limit_challenge_then_block(self, client):
        ip = "203.0.113.50"
        for i in range(3):
            await client.post(
                "/v1/register/notify",
                json=_notify(f"u-rate-{i}", ip=ip),
            )
        challenge = await client.post("/v1/register/check", json=_check(ip=ip))
        assert challenge.json()["decision"] == "challenge"
        assert challenge.json()["hit_rule_id"] == "R-reg-challenge-ip-rate"
        assert challenge.json()["tags_on_notify"] == ["reg_medium_risk"]

        for i in range(3, 5):
            await client.post(
                "/v1/register/notify",
                json=_notify(f"u-rate-{i}", ip=ip),
            )
        blocked = await client.post("/v1/register/check", json=_check(ip=ip))
        assert blocked.json()["decision"] == "block"
        assert blocked.json()["hit_rule_id"] == "R-reg-block-ip-rate"

    @pytest.mark.asyncio
    async def test_notify_records_and_applies_tags(self, client):
        check = await client.post(
            "/v1/register/check",
            json=_check(ip="203.0.113.60"),
        )
        for i in range(3):
            await client.post(
                "/v1/register/notify",
                json=_notify(f"u-challenge-{i}", ip="203.0.113.60"),
            )
        check2 = await client.post("/v1/register/check", json=_check(ip="203.0.113.60"))
        tags = check2.json()["tags_on_notify"]

        notify = await client.post(
            "/v1/register/notify",
            json={
                **_notify("u-new-challenge", decision="challenge", ip="203.0.113.60"),
                "tags_on_notify": tags,
                "check_trace_id": check2.json()["trace_id"],
            },
        )
        assert notify.status_code == 200
        assert notify.json()["recorded"] is True
        assert notify.json()["applied_tags"] == ["reg_medium_risk"]

        tag_resp = await client.get(f"/v1/user/u-new-challenge/tags?app_id={APP}")
        assert "reg_medium_risk" in tag_resp.json()["tags"]

    @pytest.mark.asyncio
    async def test_notify_blocked_decision_rejected(self, client):
        resp = await client.post(
            "/v1/register/notify",
            json=_notify("u-blocked", decision="block", ip="1.1.1.1"),
        )
        assert resp.status_code == 400

    @pytest.mark.asyncio
    async def test_new_user_still_uses_default_bundle_on_content(self, client):
        """注册打标 reg_medium_risk 不自动走 strict；新用户默认常规范式。"""
        await client.post(
            "/v1/register/notify",
            json={
                **_notify("u-default-bundle", decision="challenge", ip="203.0.113.70"),
                "tags_on_notify": ["reg_medium_risk"],
            },
        )
        submit = await client.post(
            "/v1/content/submit",
            json={
                "request_id": str(uuid.uuid4()),
                "app_id": APP,
                "scene": "post",
                "biz_content_id": "cap08-default-bundle",
                "content": {"text": "hello world", "images": [], "metadata": {}},
                "context": {"user_id": "u-default-bundle"},
            },
        )
        assert submit.status_code == 200

        import asyncio

        cid = submit.json()["content_id"]
        for _ in range(50):
            vis = await client.get(f"/v1/content/{cid}/visibility")
            if vis.json().get("governance_status") == "completed":
                break
            await asyncio.sleep(0.02)
        final = vis.json()
        assert final["policy_bundle"] == "default"
        assert final["governance_decision"] == "pass"
