from src.core.exceptions import BizException
from src.modules.role.schema import RoleUpdate
from src.modules.role.model import Role
from src.modules.role.schema import RoleCreate
from src.modules.permission.repository import PermissionRepository
from src.modules.role.repository import RoleRepository
from src.modules.audit.service import AuditService
from src.modules.user.model import User
from sqlalchemy.ext.asyncio import AsyncSession


class RoleService:
    # V2 角色模块错误码（数字码规范）：
    # 35001 角色不存在；35002 内置角色不可删除；35003 角色已存在；35004 角色无效权限 ID
    ERR_ROLE_NOT_FOUND = 35001
    ERR_SYSTEM_ROLE_PROTECTED = 35002
    ERR_ROLE_EXISTS = 35003
    ERR_INVALID_PERM_IDS = 35004

    def __init__(self, db: AsyncSession, operator: User | None = None, ip_address: str | None = None):
        self.repo = RoleRepository(db)
        self.permission_repo = PermissionRepository(db)
        self.audit = AuditService(db)
        self.operator = operator
        self.ip_address = ip_address

    async def _invalidate_role_cache(self, role_id: int) -> None:
        from src.core.deps import invalidate_role_perm_cache
        await invalidate_role_perm_cache(self.repo.db, role_id)

    async def create_role(self, data: RoleCreate) -> Role:
        # 检查 code 是否已存在
        role = await self.repo.get_by_code(data.code)
        if role:
            raise BizException(code=self.ERR_ROLE_EXISTS, message=f"角色 {data.code}-{data.name} 已经存在")

        role = Role(**data.model_dump())
        role = await self.repo.create(role)
        await self.audit.record(
            self.operator, "create", "role", target_id=role.id,
            detail={"code": role.code, "name": role.name}, ip_address=self.ip_address,
        )
        return role

    async def get_role(self, role_id: int) -> Role:
        # 查不到抛异常（35001 角色不存在）
        role = await self.repo.get_by_id(role_id)
        if not role:
            raise BizException(code=self.ERR_ROLE_NOT_FOUND, message=f"角色 {role_id} 不存在")
        return role

    async def list_roles(self) -> list[Role]:
        roles = await self.repo.get_all()
        return roles

    async def update_role(self, role_id: int, data: RoleUpdate) -> Role:
        role = await self.get_role(role_id)
        role.name = data.name or role.name
        role.description = data.description or role.description
        role = await self.repo.update(role)
        await self.audit.record(
            self.operator, "update", "role", target_id=role.id,
            detail={"name": role.name, "description": role.description},
            ip_address=self.ip_address,
        )
        return role

    async def delete_role(self, role_id: int) -> None:
        role = await self.get_role(role_id)
        # V2 内置角色删除守卫：is_system=true 不可删除（35002）
        if role.is_system:
            raise BizException(
                code=self.ERR_SYSTEM_ROLE_PROTECTED, message="内置角色不可删除"
            )
        await self.repo.delete_by_id(role_id)
        await self._invalidate_role_cache(role_id)
        await self.audit.record(
            self.operator, "delete", "role", target_id=role_id,
            detail={"code": role.code, "name": role.name}, ip_address=self.ip_address,
        )

    async def assign_permissions(self, role_id: int, permission_ids: list[int]) -> Role:
        # 1. 查找角色，不存在抛 35001
        role = await self.get_role(role_id)
        # 2. 根据 permission_ids 批量查询 Permission 对象
        permission_list = await self.permission_repo.get_by_ids(permission_ids)

        # 3. 校验：如果查到的数量 != 传入的数量，说明有无效 ID，抛 35004
        if len(permission_list) != len(permission_ids):
            raise BizException(code=self.ERR_INVALID_PERM_IDS, message="权限 ID 列表中包含无效 ID")

        # 4. 直接替换角色的权限列表：role.permissions = permission_list
        role.permissions = permission_list

        # 5. flush + refresh
        await self.repo.update(role)
        # 角色权限变更 → 主动失效挂该角色用户的权限缓存（实时生效）
        await self._invalidate_role_cache(role_id)
        await self.audit.record(
            self.operator, "update", "role", target_id=role.id,
            detail={"assign_permissions": permission_ids}, ip_address=self.ip_address,
        )
        # 6. 返回更新后的 role（会自动带上新的 permissions）
        return role

    async def search_page(self, offset: int,
                          limit: int,
                          keyword: str | None) -> tuple[list[Role], int]:
        return await self.repo.search_page(offset, limit, keyword)
