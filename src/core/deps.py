from fastapi import Depends
from fastapi.params import Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import json

from src.infra.database import get_db
from src.core.exceptions import BizException
from src.utils.jwt_utils import verify_jwt, oauth2_scheme
from src.modules.user.model import User
from src.modules.role.model import Role, user_roles, role_permissions
from src.modules.permission.model import Permission
from src.infra.redis_cache import get_redis_client


# oauth2_scheme  是  fastapi 自带的功能，从 Authorization 头中提取 bearer 开头的 token
# 以后前端发送请求；
# GET xxx
# Authorization: Bearer <你的令牌>

# 根据 token 的用户id ，查询用户的详细信息（未来包含角色、权限等）
async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """从 JWT token 中解析当前登录用户，用于保护接口"""
    try:
        print(f"前端传递的token: {token}")
        payload = verify_jwt(token)
        user_id = int(payload.get("sub"))
    except Exception as e:
        print(f"token 校验失败: {token} 异常信息: {e}")
        raise BizException(code=401, message="未登录或 token 已过期")

    user = await db.get(User, user_id)
    if not user:
        raise BizException(code=401, message="用户不存在")
    if not user.is_active:
        raise BizException(code=401, message="账号已被禁用")

    return user

# api/v1/users?page=1&page_size=10&keyword=张三
# select * from users where name like '%张三%' limit 20,10
class PageParams:
    """通用分页参数，通过 Depends 注入到接口中"""
    def __init__(
        self,
        page: int = Query(1, ge=1, description="页码，从1开始"),
        page_size: int = Query(10, ge=1, le=100, description="每页条数"),
        keyword: str | None = Query(None, description="搜索关键词"),
    ):
        self.page = page
        self.page_size = page_size
        self.keyword = keyword

    # 动态计算 offset 值，用于 SQL 查询中的 LIMIT 子句
    @property
    def offset(self) -> int:
        """计算 SQL OFFSET"""
        return (self.page - 1) * self.page_size


# ===== V2 RBAC 授权核心 =====

PERM_CACHE_PREFIX = "perm:"
PERM_CACHE_TTL = 60  # 秒


async def _load_user_permission_codes(user: User, db: AsyncSession) -> set[str]:
    """取用户的全部权限码（角色权限并集，单次 JOIN 查询），带可选 Redis 缓存（TTL 60s）"""
    cache_key = f"{PERM_CACHE_PREFIX}{user.id}"
    client = await get_redis_client()
    cached = await client.get(cache_key)
    if cached is not None:
        return set(json.loads(cached))

    stmt = (
        select(Permission.code)
        .select_from(user_roles)
        .where(user_roles.c.user_id == user.id)
        .join(role_permissions, role_permissions.c.role_id == user_roles.c.role_id)
        .join(Permission, Permission.id == role_permissions.c.permission_id)
        .distinct()
    )
    result = await db.execute(stmt)
    codes = {row[0] for row in result.all()}

    await client.set(cache_key, json.dumps(sorted(codes)), ex=PERM_CACHE_TTL)
    return codes


async def invalidate_user_perm_cache(user_id: int) -> None:
    """用户角色变更/删除后主动失效权限缓存（下一次请求实时查库生效）"""
    client = await get_redis_client()
    await client.delete(f"{PERM_CACHE_PREFIX}{user_id}")


async def invalidate_role_perm_cache(db: AsyncSession, role_id: int) -> None:
    """角色权限变更/删除后，失效所有挂该角色用户的缓存"""
    result = await db.execute(
        select(user_roles.c.user_id).where(user_roles.c.role_id == role_id)
    )
    client = await get_redis_client()
    for row in result.all():
        await client.delete(f"{PERM_CACHE_PREFIX}{row[0]}")


def require_permission(code: str):
    """
    V2 权限码拦截依赖工厂：`Depends(require_permission("agent:create"))`

    判定流程（rbac-plan §2.1）：
    1. get_current_user（未登录/失效/禁用 → 401）；
    2. 非 system:* 码且 user.is_superuser → 直接放行（超管短路，不查库）；
       system:* 码不做超管短路（超管仍受 system:* 约束，按实时查库判定）；
    3. 实时查库取角色权限并集（user → user_roles → roles → role_permissions → permissions）；
    4. 隐式 list 兜底：用户任一 {module}:xxx 码补齐 {module}:list；
    5. 精确匹配，通过放行；否则 40301「无权限」。
    权限码判定为精确字符串匹配，不支持通配符。
    """

    async def dependency(
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        is_system_code = code.startswith("system:")
        if not is_system_code and user.is_superuser:
            return user

        codes = await _load_user_permission_codes(user, db)
        # 隐式 list 兜底：模块前缀 = 第一段（system:* 不参与）
        allowed = set(codes)
        for c in codes:
            if c.startswith("system:"):
                continue
            module_prefix = c.split(":", 1)[0]
            allowed.add(f"{module_prefix}:list")

        if code not in allowed:
            raise BizException(code=40301, message="无权限")
        return user

    return dependency
