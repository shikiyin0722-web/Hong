"""系统管理域 RBAC 单元测试：用户 / 角色 / 权限 / 审计。

覆盖：匿名 401、viewer/operator 缺 system:* → 40301、内置角色删除 35002、
角色不存在 35001、角色重码 35003、无效权限 35004、权限重码 30001、
权限不存在 30003、密码 <8 → 30004、审计查询 system:audit:view（含 system:* 不做
超管短路）、各写操作写入审计并可查回。
"""
import pytest
from sqlalchemy import select

from test.conftest import (
    assert_biz, assert_ok, assert_unauthorized, auth_header, make_user, make_role,
)
from src.modules.audit.model import AuditLog
from src.modules.user.model import User


# ============================ 用户 users ============================

@pytest.mark.asyncio
async def test_anonymous_create_user_401(client, seed):
    r = await client.post("/api/v1/users", json={"username": "x", "email": "x@t.com", "password": "password123"})
    assert_unauthorized(r)


@pytest.mark.asyncio
async def test_viewer_create_user_40301(client, seed):
    r = await client.post("/api/v1/users", headers=auth_header(seed["viewer"]),
                          json={"username": "x", "email": "x@t.com", "password": "password123"})
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_operator_create_user_40301(client, seed):
    """operator 无 system:user:manage → 40301（业务写权限不覆盖系统管理）。"""
    r = await client.post("/api/v1/users", headers=auth_header(seed["operator"]),
                          json={"username": "x", "email": "x@t.com", "password": "password123"})
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_admin_create_user_success_and_audit(client, session, seed):
    r = await client.post("/api/v1/users", headers=auth_header(seed["admin"]),
                          json={"username": "newbie", "email": "newbie@t.com", "password": "password123"})
    data = assert_ok(r)
    assert data["username"] == "newbie"
    assert data["id"]

    created = (await session.execute(select(User).where(User.username == "newbie"))).scalar_one()
    assert created.id == data["id"]

    logs = (await session.execute(
        select(AuditLog).where(AuditLog.module == "user", AuditLog.action == "create")
    )).scalars().all()
    assert len(logs) == 1
    assert logs[0].username == "admin"
    assert logs[0].target_id == created.id


@pytest.mark.asyncio
async def test_admin_create_user_password_too_short_30004(client, seed):
    r = await client.post("/api/v1/users", headers=auth_header(seed["admin"]),
                          json={"username": "shortpw", "email": "s@t.com", "password": "short"})
    assert_biz(r, 30004)


@pytest.mark.asyncio
async def test_viewer_assign_roles_40301(client, seed):
    r = await client.put(f"/api/v1/users/{seed['viewer'].id}/roles",
                         headers=auth_header(seed["viewer"]), json={"role_ids": []})
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_admin_assign_roles_success(client, session, seed):
    """admin 给 viewer_user 换成 operator 角色 → 200；DB 中角色生效。"""
    operator_role_id = seed["roles"]["operator"].id
    r = await client.put(f"/api/v1/users/{seed['viewer'].id}/roles",
                        headers=auth_header(seed["admin"]), json={"role_ids": [operator_role_id]})
    data = assert_ok(r)
    codes = [role["code"] for role in data["roles"]]
    assert codes == ["operator"]


@pytest.mark.asyncio
async def test_viewer_delete_user_40301(client, seed):
    r = await client.delete(f"/api/v1/users/{seed['operator'].id}", headers=auth_header(seed["viewer"]))
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_admin_delete_user_success_and_audit(client, session, seed):
    victim = await make_user(session, "victim")
    await session.commit()
    r = await client.delete(f"/api/v1/users/{victim.id}", headers=auth_header(seed["admin"]))
    assert_ok(r)
    assert (await session.execute(select(User).where(User.id == victim.id))).scalar_one_or_none() is None

    logs = (await session.execute(
        select(AuditLog).where(AuditLog.module == "user", AuditLog.action == "delete")
    )).scalars().all()
    assert any(l.target_id == victim.id for l in logs)


@pytest.mark.asyncio
async def test_get_users_list_requires_login_only(client, seed):
    """读列表仅需登录：viewer 也能 GET /users → 200。"""
    r = await client.get("/api/v1/users", headers=auth_header(seed["viewer"]))
    assert_ok(r)


@pytest.mark.asyncio
async def test_get_user_detail_and_roles_ok_for_viewer(client, seed):
    """详情/用户角色列表仅需登录：viewer GET /users/{id}、/users/{id}/roles → 200。"""
    uid = seed["operator"].id
    r1 = await client.get(f"/api/v1/users/{uid}", headers=auth_header(seed["viewer"]))
    assert assert_ok(r1)["id"] == uid
    r2 = await client.get(f"/api/v1/users/{uid}/roles", headers=auth_header(seed["viewer"]))
    assert isinstance(assert_ok(r2), list)


@pytest.mark.asyncio
async def test_get_user_detail_anonymous_401(client, seed):
    r = await client.get(f"/api/v1/users/{seed['operator'].id}")
    assert_unauthorized(r)


# ============================ 角色 roles ============================

@pytest.mark.asyncio
async def test_viewer_create_role_40301(client, seed):
    r = await client.post("/api/v1/roles", headers=auth_header(seed["viewer"]),
                          json={"code": "custom", "name": "自定义"})
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_admin_create_role_success_and_audit(client, session, seed):
    r = await client.post("/api/v1/roles", headers=auth_header(seed["admin"]),
                          json={"code": "auditor", "name": "审计员"})
    data = assert_ok(r)
    assert data["code"] == "auditor"

    logs = (await session.execute(
        select(AuditLog).where(AuditLog.module == "role", AuditLog.action == "create")
    )).scalars().all()
    assert len(logs) == 1
    assert logs[0].target_id == data["id"]


@pytest.mark.asyncio
async def test_admin_create_role_duplicate_35003(client, seed):
    r = await client.post("/api/v1/roles", headers=auth_header(seed["admin"]),
                          json={"code": "viewer", "name": "重复"})
    assert_biz(r, 35003)


@pytest.mark.asyncio
async def test_delete_builtin_role_35002(client, seed):
    """内置角色（is_system=True）删除 → 35002。"""
    r = await client.delete(f"/api/v1/roles/{seed['roles']['viewer'].id}", headers=auth_header(seed["admin"]))
    assert_biz(r, 35002)


@pytest.mark.asyncio
async def test_delete_missing_role_35001(client, seed):
    r = await client.delete("/api/v1/roles/999999", headers=auth_header(seed["admin"]))
    assert_biz(r, 35001)


@pytest.mark.asyncio
async def test_update_missing_role_35001(client, seed):
    r = await client.put("/api/v1/roles/999999", headers=auth_header(seed["admin"]),
                         json={"name": "x"})
    assert_biz(r, 35001)


@pytest.mark.asyncio
async def test_update_role_permissions_invalid_id_35004(client, seed):
    r = await client.put(f"/api/v1/roles/{seed['roles']['viewer'].id}/permissions",
                         headers=auth_header(seed["admin"]), json={"permission_ids": [999999]})
    assert_biz(r, 35004)


@pytest.mark.asyncio
async def test_viewer_update_role_permissions_40301(client, seed):
    r = await client.put(f"/api/v1/roles/{seed['roles']['viewer'].id}/permissions",
                         headers=auth_header(seed["viewer"]), json={"permission_ids": []})
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_delete_custom_role_success(client, session, seed):
    role = await make_role(session, "temp_role", "临时", is_system=False)
    await session.commit()
    r = await client.delete(f"/api/v1/roles/{role.id}", headers=auth_header(seed["admin"]))
    assert_ok(r)


@pytest.mark.asyncio
async def test_get_role_detail_ok_for_viewer(client, seed):
    """角色详情仅需登录：viewer GET /roles/{id} → 200，含 permissions 字段。"""
    rid = seed["roles"]["viewer"].id
    r = await client.get(f"/api/v1/roles/{rid}", headers=auth_header(seed["viewer"]))
    data = assert_ok(r)
    assert data["id"] == rid
    assert isinstance(data["permissions"], list)


# ============================ 权限 permissions ============================

@pytest.mark.asyncio
async def test_viewer_create_permission_40301(client, seed):
    r = await client.post("/api/v1/permissions", headers=auth_header(seed["viewer"]),
                          json={"code": "custom:read", "name": "自定义"})
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_admin_create_permission_success_and_audit(client, session, seed):
    r = await client.post("/api/v1/permissions", headers=auth_header(seed["admin"]),
                          json={"code": "report:view", "name": "看报表", "module": "report"})
    data = assert_ok(r)
    assert data["code"] == "report:view"

    logs = (await session.execute(
        select(AuditLog).where(AuditLog.module == "permission", AuditLog.action == "create")
    )).scalars().all()
    assert len(logs) == 1


@pytest.mark.asyncio
async def test_admin_create_permission_duplicate_30001(client, seed):
    r = await client.post("/api/v1/permissions", headers=auth_header(seed["admin"]),
                          json={"code": "agent:list", "name": "重复"})
    assert_biz(r, 30001)


@pytest.mark.asyncio
async def test_get_missing_permission_30003(client, seed):
    r = await client.get("/api/v1/permissions/999999", headers=auth_header(seed["viewer"]))
    assert_biz(r, 30003)


@pytest.mark.asyncio
async def test_viewer_list_permissions_ok(client, seed):
    """读权限列表仅需登录：viewer → 200。"""
    r = await client.get("/api/v1/permissions/", headers=auth_header(seed["viewer"]))
    assert_ok(r)


@pytest.mark.asyncio
async def test_get_permission_detail_ok_for_viewer(client, session, seed):
    """权限详情仅需登录：viewer 取一个已存在权限 → 200。"""
    from sqlalchemy import select as sel
    from src.modules.permission.model import Permission
    pid = (await session.execute(sel(Permission.id).where(Permission.code == "agent:list"))).scalar_one()
    r = await client.get(f"/api/v1/permissions/{pid}", headers=auth_header(seed["viewer"]))
    data = assert_ok(r)
    assert data["code"] == "agent:list"


# ============================ 审计 audit ============================

@pytest.mark.asyncio
async def test_viewer_audit_logs_40301(client, seed):
    r = await client.get("/api/v1/audit-logs", headers=auth_header(seed["viewer"]))
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_operator_audit_logs_40301(client, seed):
    r = await client.get("/api/v1/audit-logs", headers=auth_header(seed["operator"]))
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_superuser_without_audit_code_40301(client, session, seed):
    """潜规则：system:* 不做超管短路。构造 is_superuser=True 但仅挂 viewer 角色
    （无 system:audit:view）→ GET /audit-logs → 40301。"""
    su_no_sys = await make_user(session, "su_no_sys", is_superuser=True,
                                roles=[seed["roles"]["viewer"]])
    await session.commit()
    r = await client.get("/api/v1/audit-logs", headers=auth_header(su_no_sys))
    assert_biz(r, 40301)


@pytest.mark.asyncio
async def test_admin_audit_logs_ok_and_filters(client, session, seed):
    """admin 有 system:audit:view → 200；写入的 user create 审计可按 module=user 查到。"""
    # 触发一条 user 模块审计
    await client.post("/api/v1/users", headers=auth_header(seed["admin"]),
                      json={"username": "audited_u", "email": "au@t.com", "password": "password123"})

    r = await client.get("/api/v1/audit-logs", headers=auth_header(seed["admin"]),
                        params={"module": "user"})
    data = assert_ok(r)
    assert data["total"] >= 1
    assert all(item["module"] == "user" for item in data["items"])
    assert any(item["username"] == "admin" and item["action"] == "create" for item in data["items"])


@pytest.mark.asyncio
async def test_admin_audit_logs_username_filter(client, session, seed):
    await client.post("/api/v1/users", headers=auth_header(seed["admin"]),
                      json={"username": "filt_u", "email": "filt@t.com", "password": "password123"})
    r = await client.get("/api/v1/audit-logs", headers=auth_header(seed["admin"]),
                        params={"username": "admin"})
    data = assert_ok(r)
    assert data["total"] >= 1
    assert all(item["username"] and "admin" in item["username"] for item in data["items"])
