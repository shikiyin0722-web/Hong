from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.role.repository import RoleRepository
from src.core.exceptions import BizException
from src.modules.user.model import User
from src.modules.user.schema import UserCreate
from src.modules.user.repository import UserRepository
from src.modules.audit.service import AuditService
from src.utils.password_utils import hash_password


class UserService:
    # V2 系统管理错误码（数字码规范）：
    # 30004 密码长度不足 8 位（创建用户时校验）
    # 用户名/邮箱已存在沿用现状 code=400；30001/30002 为 assign_roles 既有码
    ERR_PASSWORD_TOO_SHORT = 30004

    def __init__(self, db: AsyncSession, operator: User | None = None, ip_address: str | None = None):
        self.repo = UserRepository(db)
        self.role_repo = RoleRepository(db)
        self.audit = AuditService(db)
        self.operator = operator
        self.ip_address = ip_address

    async def _invalidate_user_cache(self, user_id: int) -> None:
        from src.core.deps import invalidate_user_perm_cache
        await invalidate_user_perm_cache(user_id)

    async def create_user(self, data: UserCreate) -> User:
        # V2 密码策略：初始密码长度 ≥ 8（仅创建时校验，登录/编辑不做）
        if not data.password or len(data.password) < 8:
            raise BizException(code=self.ERR_PASSWORD_TOO_SHORT, message="密码长度不足 8 位")
        if await self.repo.get_by_username(data.username):
            raise BizException(code=400, message="用户名已存在")
        if await self.repo.get_by_email(data.email):
            raise BizException(code=400, message="邮箱已存在")

        user = User(
            username=data.username,
            email=data.email,
            hashed_password=hash_password(data.password),  # 项目开发时用 bcrypt 等加密
        )
        user = await self.repo.create(user)
        await self.audit.record(
            self.operator, "create", "user", target_id=user.id,
            detail={"username": user.username, "email": user.email},
            ip_address=self.ip_address,
        )
        return user

    async def get_user(self, user_id: int) -> User:
        user = await self.repo.get_by_id(user_id)
        if not user:
            raise BizException(code=404, message="用户不存在")
        return user

    async def list_users(self, offset: int = 0, limit: int = 100):
        return await self.repo.get_all(offset=offset, limit=limit)

    async def assign_roles(self, user_id: int, role_ids: list[int]) -> User:
        # 1. 查找用户，不存在抛异常
        user = await self.repo.get_by_id(user_id)
        if not user:
            raise BizException(code=30001, message="用户不存在")

        # 2. 通过 RoleRepository.get_by_ids(role_ids) 批量查询角色
        role_list = await self.role_repo.get_by_ids(role_ids)

        # 3. 校验数量是否匹配
        if len(role_list) != len(role_ids):
            raise BizException(code=30002, message="有部分角色不存在")

        # 4. user.roles = role_list（整体替换）
        user.roles = role_list
        # 5. flush + refresh
        await self.repo.update(user)
        # 用户角色变更 → 主动失效权限缓存（实时生效）
        await self._invalidate_user_cache(user_id)
        await self.audit.record(
            self.operator, "update", "user", target_id=user_id,
            detail={"assign_roles": role_ids}, ip_address=self.ip_address,
        )
        # 6. 返回 user
        return user

    async def get_user_with_roles(self, user_id: int) -> User:
        # 和 get_user 一样，但返回的 User 对象会自动带上 roles
        user = await self.repo.get_by_id(user_id)

        # 因为 User.roles 设置了 lazy="selectin"，所以不需要额外操作
        # 直接复用 get_user 即可
        return user

    async def search_page(self, offset: int,
                          limit: int,
                          keyword: str | None) -> tuple[list[User], int]:
        return await self.repo.search_page(offset, limit, keyword)

    async def delete_user(self, user_id: int) -> None:
        user = await self.repo.get_by_id(user_id)
        await self.repo.delete_by_id(user_id)
        # 用户删除 → 失效其权限缓存；user_roles 级联清理；
        # 名下资源 created_by 由 FK ON DELETE SET NULL 置空（变公共资源）
        await self._invalidate_user_cache(user_id)
        await self.audit.record(
            self.operator, "delete", "user", target_id=user_id,
            detail={"username": user.username if user else None},
            ip_address=self.ip_address,
        )
