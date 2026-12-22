"""权限判定 / 依赖域单元测试：/users/me、隐式 list 兜底、超管 ["*"]、
角色改权限实时生效、token 级 401。

覆盖：
- 超管 /users/me permission_codes == ["*"]
- 普通用户 /users/me 为角色权限并集 + 隐式 list 兜底
- 隐式 list：只持 agent:create 的用户可 GET /agents（200），但 GET /models → 40301
- 角色改权限后同一用户下一次请求按新权限生效（缓存失效）
- 匿名 / 非法 token / 不存在用户 / 禁用用户 → 401
"""
import pytest

from test.conftest import (
    assert_biz, assert_ok, assert_unauthorized, auth_header,
    make_user, make_role,
)
from src.utils.jwt_utils import encode_jwt


# ============================ /users/me 权限码 ============================

@pytest.mark.asyncio
async def test_superuser_me_permission_codes_star(client, seed):
    """超管 /users/me → permission_codes == ["*"]。"""
    r = await client.get("/api/v1/users/me", headers=auth_header(seed["admin"]))
    data = assert_ok(r)
    assert data["permission_codes"] == ["*"]
    assert data["user"]["username"] == "admin"


@pytest.mark.asyncio
async def test_normal_user_me_union_and_implicit_list(client, session, seed):
    """普通用户 permission_codes = 角色权限并集，并补齐隐式 {module}:list。"""
    # 仅持 agent:create（无 agent:list）
    role = await make_role(session, "creator_only", "只创建", permission_codes=["agent:create"])
    user = await make_user(session, "creator", roles=[role])
    await session.commit()

    r = await client.get("/api/v1/users/me", headers=auth_header(user))
    data = assert_ok(r)
    codes = data["permission_codes"]
    assert "agent:create" in codes
    # 隐式 list 兜底：出现 agent:create 即补齐 agent:list
    assert "agent:list" in codes


# ============================ 隐式 list 放行 ============================

@pytest.mark.asyncio
async def test_implicit_list_grants_module_list_endpoint(client, session, seed):
    """只持 agent:create 的用户 GET /agents（需 agent:list）→ 200（隐式 list）。"""
    role = await make_role(session, "creator_only2", "只创建", permission_codes=["agent:create"])
    user = await make_user(session, "creator2", roles=[role])
    await session.commit()

    r = await client.get("/api/v1/agents", headers=auth_header(user))
    assert_ok(r)


@pytest.mark.asyncio
async def test_implicit_list_does_not_leak_other_modules(client, session, seed):
    """隐式 list 只补齐自身模块：只有 agent:create 的用户访问 /models → 40301。"""
    role = await make_role(session, "creator_only3", "只创建", permission_codes=["agent:create"])
    user = await make_user(session, "creator3", roles=[role])
    await session.commit()

    r = await client.get("/api/v1/models", headers=auth_header(user))
    assert_biz(r, 40301)


# ============================ 角色改权限实时生效 ============================

@pytest.mark.asyncio
async def test_role_permission_change_takes_effect_immediately(client, session, seed):
    """viewer 先能 GET /agents（有 agent:list）；管理员把 viewer 角色权限清空后，
    同一 viewer token 下一次请求即 40301（缓存失效 + 实时查库）。"""
    viewer = seed["viewer"]
    viewer_role = seed["roles"]["viewer"]

    # 1) 初始有 agent:list → 200（顺带把权限写入 perm 缓存）
    r1 = await client.get("/api/v1/agents", headers=auth_header(viewer))
    assert_ok(r1)

    # 2) 管理员把 viewer 角色权限改为空集
    r2 = await client.put(f"/api/v1/roles/{viewer_role.id}/permissions",
                         headers=auth_header(seed["admin"]), json={"permission_ids": []})
    assert_ok(r2)

    # 3) 同一 token 再请求 → 40301（实时生效）
    r3 = await client.get("/api/v1/agents", headers=auth_header(viewer))
    assert_biz(r3, 40301)


# ============================ token 级 401 ============================

@pytest.mark.asyncio
async def test_anonymous_me_401(client, seed):
    r = await client.get("/api/v1/users/me")
    assert_unauthorized(r)


@pytest.mark.asyncio
async def test_invalid_token_401(client, seed):
    r = await client.get("/api/v1/users/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert_unauthorized(r)


@pytest.mark.asyncio
async def test_token_for_nonexistent_user_401(client, seed):
    token = encode_jwt({"sub": "999999", "username": "ghost", "email": "g@t.com"})
    r = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})
    assert_unauthorized(r)


@pytest.mark.asyncio
async def test_token_for_disabled_user_401(client, session, seed):
    disabled = await make_user(session, "late_disabled", is_active=False)
    await session.commit()
    r = await client.get("/api/v1/users/me", headers=auth_header(disabled))
    assert_unauthorized(r)
