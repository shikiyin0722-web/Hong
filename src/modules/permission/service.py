from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.permission.schema import PermissionUpdate
from src.core.exceptions import BizException
from src.modules.permission.model import Permission
from src.modules.permission.repository import PermissionRepository
from src.modules.permission.schema import PermissionCreate
from src.modules.audit.service import AuditService
from src.modules.user.model import User


class PermissionService:
    # V2 权限模块错误码（数字码规范）：
    # 30001 权限码已存在；30003 权限不存在（现状 ERR_PERM_NOT_FOUND=40003，规范为 30003）
    ERR_PERM_CODE_EXISTS = 30001
    ERR_PERM_NOT_FOUND = 30003

    def __init__(self, db: AsyncSession, operator: User | None = None, ip_address: str | None = None):
        self.repo = PermissionRepository(db)
        self.audit = AuditService(db)
        self.operator = operator
        self.ip_address = ip_address

    async def create_permission(self, data: PermissionCreate) -> Permission:
        # 1. 检查 code 是否已存在，已存在则抛 30001
        perm = await self.repo.get_by_code(data.code)
        if perm:
            raise BizException(code=self.ERR_PERM_CODE_EXISTS, message="权限码已存在")

        # 2. 创建 Permission 对象
        perm = Permission(
            code=data.code, name=data.name,
            description=data.description, module=data.module,
        )
        # 3. 调用 repo.create() 保存；数据库保存后，perm 对象中还会有 id 字段
        await self.repo.create(perm)
        await self.audit.record(
            self.operator, "create", "permission", target_id=perm.id,
            detail={"code": perm.code, "name": perm.name, "module": perm.module},
            ip_address=self.ip_address,
        )
        return perm

    async def get_permission(self, permission_id: int) -> Permission:
        # 查不到抛 30003 权限不存在
        perm = await self.repo.get_by_id(permission_id)
        if not perm:
            raise BizException(code=self.ERR_PERM_NOT_FOUND, message="权限不存在")

        return perm

    async def list_permissions(self) -> list[Permission]:
        # 调用 repo.get_all()
        perms = await self.repo.get_all()
        return perms

    async def update_permission(self, permission_id: int, data: PermissionUpdate) -> Permission:
        # 1. 查找权限，不存在抛异常
        perm = await self.get_permission(permission_id)

        # 2. 只更新 data 中非 None 的字段
        if data.name is not None:
            perm.name = data.name
        if data.description is not None:
            perm.description = data.description
        if data.module is not None:
            perm.module = data.module

        # 3. 调用 repo.update()
        perm = await self.repo.update(perm)
        await self.audit.record(
            self.operator, "update", "permission", target_id=perm.id,
            detail={"code": perm.code, "name": perm.name},
            ip_address=self.ip_address,
        )
        return perm

    async def delete_permission(self, permission_id: int) -> None:
        # 先查存在性（30003），再删除
        perm = await self.get_permission(permission_id)
        await self.repo.delete_by_id(permission_id)
        # 权限被删 → 挂该权限角色的用户权限集变化，实时查库自然生效
        await self.audit.record(
            self.operator, "delete", "permission", target_id=permission_id,
            detail={"code": perm.code}, ip_address=self.ip_address,
        )

    async def search_page(self, offset: int,
                          limit: int,
                          keyword: str | None) -> tuple[list[Permission], int]:
        return await self.repo.search_page(offset, limit, keyword)
