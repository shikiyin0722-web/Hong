"""认证 / 验证码 RBAC 相关单元测试。

覆盖：
- 验证码一次性作废（失败后同 key 再验 → 10001）
- 登录成功 / 失败 / 禁用 / 验证码错误 的业务码（走 AuthService 业务层）
- 登录成功/失败写审计（login_success / login_fail）

注意：POST /api/v1/auth/login 当前存在实现缺陷（src/modules/auth/api.py:19
`request: Request = Depends()` 误用，导致 FastAPI 把 Request.__init__ 的
scope/data 当必填 body，接口恒 422），故登录逻辑以 AuthService 直调覆盖，
并在下方用 xfail 用例记录该接口级缺陷（详见测试报告「发现的问题」）。
"""
import pytest
from sqlalchemy import select

from test.conftest import (
    assert_biz, assert_ok, issue_captcha, make_user, _fake_redis,
)
from src.modules.audit.model import AuditLog
from src.modules.auth.service import AuthService
from src.modules.auth.schema import LoginRequest


async def _seed_captcha(key: str, code: str) -> None:
    """直接向 fakeredis 写入一个验证码，供 AuthService 登录流程消费。"""
    await _fake_redis.set(f"captcha:{key}", code)


# ============================ 验证码接口 ============================

@pytest.mark.asyncio
async def test_captcha_one_time_invalidated_after_wrong_code(client):
    """提交错误验证码 → 10002，且同 key 立即作废，再验（即便用对码）→ 10001。"""
    key, code = await issue_captcha(client)

    resp = await client.post("/api/v1/captcha", json={"key": key, "code": "ZZZZ" if code != "ZZZZ" else "YYYY"})
    assert_biz(resp, 10002)

    resp2 = await client.post("/api/v1/captcha", json={"key": key, "code": code})
    assert_biz(resp2, 10001)


@pytest.mark.asyncio
async def test_captcha_correct_code_succeeds_and_consumes(client):
    key, code = await issue_captcha(client)
    resp = await client.post("/api/v1/captcha", json={"key": key, "code": code.lower()})
    assert assert_ok(resp) is True
    resp2 = await client.post("/api/v1/captcha", json={"key": key, "code": code})
    assert_biz(resp2, 10001)


@pytest.mark.asyncio
async def test_captcha_missing_key_returns_10001(client):
    resp = await client.post("/api/v1/captcha", json={"key": "no-such-key", "code": "ABCD"})
    assert_biz(resp, 10001)


# ============================ 登录（业务层） ============================

@pytest.mark.asyncio
async def test_login_success_returns_token_and_writes_audit(session, seed):
    """正确验证码 + 正确密码 → 返回 token，写 login_success 审计。"""
    await _seed_captcha("k-success", "ABCD")
    svc = AuthService(session, _fake_redis, ip_address="127.0.0.1")
    resp = await svc.login(LoginRequest(
        username="operator_user", password="password123",
        captcha_key="k-success", captcha_code="ABCD",
    ))
    assert resp.access_token
    assert resp.token_type == "bearer"
    await session.commit()

    logs = (await session.execute(
        select(AuditLog).where(AuditLog.action == "login_success")
    )).scalars().all()
    assert len(logs) == 1
    assert logs[0].module == "auth"
    assert logs[0].username == "operator_user"


@pytest.mark.asyncio
async def test_login_wrong_password_returns_10005_and_audit_fail(session, seed):
    """密码错误 → 10005（合并防枚举），写 login_fail 审计。"""
    await _seed_captcha("k-badpw", "ABCD")
    svc = AuthService(session, _fake_redis)
    with pytest.raises(Exception) as ei:
        await svc.login(LoginRequest(
            username="operator_user", password="wrong-pass",
            captcha_key="k-badpw", captcha_code="ABCD",
        ))
    assert getattr(ei.value, "code", None) == 10005
    await session.commit()

    logs = (await session.execute(
        select(AuditLog).where(AuditLog.action == "login_fail")
    )).scalars().all()
    assert len(logs) == 1
    assert logs[0].module == "auth"


@pytest.mark.asyncio
async def test_login_unknown_user_also_10005(session, seed):
    """用户不存在与密码错误合并为 10005（不泄露哪个字段错）。"""
    await _seed_captcha("k-nouser", "ABCD")
    svc = AuthService(session, _fake_redis)
    with pytest.raises(Exception) as ei:
        await svc.login(LoginRequest(
            username="no_such_user", password="whatever1",
            captcha_key="k-nouser", captcha_code="ABCD",
        ))
    assert getattr(ei.value, "code", None) == 10005


@pytest.mark.asyncio
async def test_login_disabled_user_returns_10004(session, seed):
    """禁用账号登录 → 10004。"""
    await make_user(session, "disabled_user", is_active=False)
    await session.commit()

    await _seed_captcha("k-disabled", "ABCD")
    svc = AuthService(session, _fake_redis)
    with pytest.raises(Exception) as ei:
        await svc.login(LoginRequest(
            username="disabled_user", password="password123",
            captcha_key="k-disabled", captcha_code="ABCD",
        ))
    assert getattr(ei.value, "code", None) == 10004


@pytest.mark.asyncio
async def test_login_wrong_captcha_returns_10002_and_audit_fail(session, seed):
    """验证码错误 → 10002（登录不了），且写 login_fail 审计。"""
    await _seed_captcha("k-badcap", "ABCD")
    svc = AuthService(session, _fake_redis)
    with pytest.raises(Exception) as ei:
        await svc.login(LoginRequest(
            username="operator_user", password="password123",
            captcha_key="k-badcap", captcha_code="WRONG",
        ))
    assert getattr(ei.value, "code", None) == 10002
    await session.commit()
    logs = (await session.execute(
        select(AuditLog).where(AuditLog.action == "login_fail")
    )).scalars().all()
    assert len(logs) == 1


# ============================ 登录接口（记录缺陷） ============================

@pytest.mark.asyncio
async def test_login_endpoint_returns_token(client, seed):
    """合法凭据经 HTTP 全链路登录 → 200 + access_token（曾因 request=Depends() 缺陷 422，已修复）。"""
    key, code = await issue_captcha(client)
    resp = await client.post("/api/v1/auth/login", json={
        "username": "operator_user", "password": "password123",
        "captcha_key": key, "captcha_code": code,
    })
    data = assert_ok(resp)
    assert data["access_token"]
