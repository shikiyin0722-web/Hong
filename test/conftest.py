"""RBAC 单元测试公共夹具（conftest）。

设计要点：
- 数据库隔离：每个用例使用 tmp_path 下的独立临时文件 SQLite（aiosqlite），
  每次 Base.metadata.create_all() 建表；**绝不连接项目根 ./chenguang.db**。
- 通过 app.dependency_overrides[get_db] 注入独立会话，请求层用
  httpx.AsyncClient(transport=ASGITransport(app=create_app()))。
- Redis：src.infra.redis_cache 已是 fakeredis，每个用例前 flushall 防权限缓存串味。
- 登录 token 用 encode_jwt 自造；密码哈希用 hash_password。
"""
import httpx
import pytest
import pytest_asyncio
from httpx import ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# 导入全部模型，保证 Base.metadata 完整
import src.modules.user.model  # noqa: F401
import src.modules.role.model  # noqa: F401
import src.modules.permission.model  # noqa: F401
import src.modules.provider.model  # noqa: F401
import src.modules.model.model  # noqa: F401
import src.modules.prompt.model  # noqa: F401
import src.modules.knowledge.model  # noqa: F401
import src.modules.tool.model  # noqa: F401
import src.modules.agent.model  # noqa: F401
import src.modules.audit.model  # noqa: F401

from src.core.base_model import Base
from src.modules.audit.model import AuditLog
from src.infra.database import get_db
from src.infra.redis_cache import _redis_client as _fake_redis
from src.main import create_app
from src.modules.permission.model import Permission
from src.modules.role.model import Role
from src.modules.user.model import User
from src.utils.jwt_utils import encode_jwt
from src.utils.password_utils import hash_password

# ---------------------------------------------------------------------------
# 测试期临时修补（不改动 src/ 业务代码）：

DEFAULT_PASSWORD = "password123"

# 全部业务 + 系统权限码（用于构造超管/管理员角色）
ALL_CODES = [
    "agent:list", "agent:create", "agent:edit", "agent:delete", "agent:test", "agent:publish",
    "model:list", "model:create", "model:edit", "model:delete",
    "prompt:list", "prompt:create", "prompt:edit", "prompt:delete", "prompt:publish",
    "knowledge:list", "knowledge:create", "knowledge:edit", "knowledge:delete", "knowledge:test",
    "tool:list", "tool:create", "tool:edit", "tool:delete", "tool:test",
    "system:user:manage", "system:role:manage", "system:permission:manage", "system:audit:view",
]
# operator：各业务模块 list/create/edit/test（不含 delete/publish/system）
OPERATOR_CODES = [
    "agent:list", "agent:create", "agent:edit", "agent:test",
    "model:list", "model:create", "model:edit",
    "prompt:list", "prompt:create", "prompt:edit",
    "knowledge:list", "knowledge:create", "knowledge:edit", "knowledge:test",
    "tool:list", "tool:create", "tool:edit", "tool:test",
]
# viewer：各模块只读 list
VIEWER_CODES = [
    "agent:list", "model:list", "prompt:list", "knowledge:list", "tool:list",
]


# ============================ 引擎 / 会话 ============================

@pytest_asyncio.fixture
async def engine(tmp_path):
    """每用例一个独立临时文件 SQLite（不接触项目根 chenguang.db）。"""
    db_file = tmp_path / "rbac_test.db"
    eng = create_async_engine(
        f"sqlite+aiosqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    try:
        yield eng
    finally:
        await eng.dispose()


@pytest_asyncio.fixture
async def session_factory(engine):
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture
async def session(session_factory):
    """供用例内直接读写 DB 使用（种子/断言）。"""
    async with session_factory() as s:
        yield s


@pytest_asyncio.fixture(autouse=True)
async def clean_perm_cache():
    """每个用例前后清空 fakeredis，避免 perm:{user_id} 缓存跨用例串味。"""
    await _fake_redis.flushall()
    try:
        yield
    finally:
        await _fake_redis.flushall()


@pytest_asyncio.fixture
async def client(engine):
    """httpx 客户端（ASGI 直连，不启动 lifespan，避免 MinIO/engine.dispose 副作用）。"""
    override_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def _override_get_db():
        async with override_factory() as s:
            try:
                yield s
                await s.commit()
            except Exception:
                await s.rollback()
                raise

    app = create_app()
    app.dependency_overrides[get_db] = _override_get_db
    transport = ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


# ============================ 构造工具 ============================

async def make_permission(session, code, name=None, module=None) -> Permission:
    perm = Permission(code=code, name=name or code, module=module)
    session.add(perm)
    await session.flush()
    await session.refresh(perm)
    return perm


async def make_role(session, code, name=None, is_system=False, permission_codes=None) -> Role:
    perm_objs = []
    if permission_codes:
        for c in permission_codes:
            perm_objs.append(await get_or_create_permission(session, c))
    role = Role(code=code, name=name or code, is_system=is_system)
    role.permissions = perm_objs
    session.add(role)
    await session.flush()
    await session.refresh(role)
    return role


async def get_or_create_permission(session, code) -> Permission:
    from sqlalchemy import select
    existing = (await session.execute(select(Permission).where(Permission.code == code))).scalar_one_or_none()
    if existing:
        return existing
    return await make_permission(session, code, module=code.split(":", 1)[0])


async def make_user(
    session, username, password=DEFAULT_PASSWORD, is_superuser=False,
    is_active=True, roles=None, email=None,
) -> User:
    user = User(
        username=username,
        email=email or f"{username}@test.com",
        hashed_password=hash_password(password),
        is_superuser=is_superuser,
        is_active=is_active,
    )
    user.roles = list(roles or [])
    session.add(user)
    await session.flush()
    await session.refresh(user)
    return user


def auth_header(user) -> dict:
    token = encode_jwt({"sub": str(user.id), "username": user.username, "email": user.email})
    return {"Authorization": f"Bearer {token}"}


def assert_biz(resp, code):
    """业务异常约定：HTTP 恒 200，看 body code。"""
    assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text}"
    body = resp.json()
    assert body["code"] == code, f"expected code={code}, got body={body}"


def assert_ok(resp):
    assert_biz(resp, 200)
    return resp.json().get("data")


def assert_unauthorized(resp):
    """匿名/失效 token：oauth2 缺 token 时 FastAPI 直接 HTTP 401 {"detail":...}；
    非法 token 时业务体 code=401。二者都算 401。"""
    if resp.status_code == 401:
        return
    body = resp.json()
    assert body.get("code") == 401, f"expected unauthorized, got {resp.status_code} {body}"


async def issue_captcha(client):
    """获取验证码并从 fakeredis 取回真实验证码值（测试专用）。"""
    resp = await client.get("/api/v1/captcha")
    data = assert_ok(resp)
    key = data["key"]
    code = await _fake_redis.get(f"captcha:{key}")
    return key, code


# ============================ 标准 RBAC 种子 ============================

@pytest_asyncio.fixture
async def seed(session):
    """构建接近 init_data.py 的最小 RBAC 世界：
    - 权限：全量业务 + system 码
    - 角色：admin(全量,is_system) / operator(业务写不含删/发布/system,is_system)
            / viewer(仅 list,is_system) / super_admin(全量,is_system)
    - 用户：admin(超管, 挂 admin+super_admin) / operator_user / viewer_user
    返回 dict，便于用例取用。所有变更已 commit。
    """
    # 权限
    for c in ALL_CODES:
        await get_or_create_permission(session, c)

    admin_role = await make_role(session, "admin", "管理员", is_system=True, permission_codes=ALL_CODES)
    super_admin_role = await make_role(session, "super_admin", "超级管理员", is_system=True, permission_codes=ALL_CODES)
    operator_role = await make_role(session, "operator", "运营", is_system=True, permission_codes=OPERATOR_CODES)
    viewer_role = await make_role(session, "viewer", "只读用户", is_system=True, permission_codes=VIEWER_CODES)

    admin = await make_user(session, "admin", is_superuser=True, roles=[admin_role, super_admin_role])
    operator = await make_user(session, "operator_user", roles=[operator_role])
    viewer = await make_user(session, "viewer_user", roles=[viewer_role])
    await session.commit()

    return {
        "admin": admin,
        "operator": operator,
        "viewer": viewer,
        "roles": {
            "admin": admin_role,
            "super_admin": super_admin_role,
            "operator": operator_role,
            "viewer": viewer_role,
        },
    }
