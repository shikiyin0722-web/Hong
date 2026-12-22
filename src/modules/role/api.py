from fastapi import APIRouter, Request, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from src.modules.role.schema import (
    RoleRead, RoleCreate, RoleUpdate, RoleAssignPermissions,
)
from src.core.base_schema import ResponseSchema, PageResult
from src.core.deps import PageParams, get_current_user, require_permission
from src.modules.role.service import RoleService
from src.modules.user.model import User
from src.infra.database import get_db

router = APIRouter(prefix="/roles", tags=["角色"])


def get_role_service(db: AsyncSession = Depends(get_db)) -> RoleService:
    return RoleService(db)


def get_role_service_with_operator(
    db: AsyncSession = Depends(get_db),
    operator: User = Depends(get_current_user),
) -> RoleService:
    """读接口用：已登录 + 传入操作者（用于审计）"""
    return RoleService(db, operator=operator)


# 写接口统一依赖：登录 + system:role:manage
_role_write = require_permission("system:role:manage")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else None


# GET /roles/search  分页搜索角色（已登录）
@router.get("/search", response_model=ResponseSchema[PageResult[RoleRead]], summary="分页搜索角色")
async def list_search_results(
    request: Request,
    svc: RoleService = Depends(get_role_service_with_operator),
    current_user: User = Depends(get_current_user),
    params: PageParams = Depends(),
):
    """分页搜索角色"""
    roles, total_count = await svc.search_page(params.offset, params.page_size, params.keyword)

    roles = [RoleRead.model_validate(p) for p in roles]

    return ResponseSchema(data=PageResult(
        items=roles,
        total=total_count,
        page=params.page,
        page_size=params.page_size,
    ))


# POST /api/v1/roles  创建角色（system:role:manage）
@router.post("", response_model=ResponseSchema[RoleRead])
async def create_role(
    request: Request,
    role: RoleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_role_write),
):
    svc = RoleService(db, operator=current_user, ip_address=_client_ip(request))
    data = await svc.create_role(role)
    return ResponseSchema[RoleRead](data=RoleRead.model_validate(data))


# GET /api/v1/roles/{role_id}  角色详情（已登录）
@router.get("/{role_id}", response_model=ResponseSchema[RoleRead])
async def get_role(
    role_id: int,
    current_user: User = Depends(get_current_user),
    service: RoleService = Depends(get_role_service_with_operator),
):
    data = await service.get_role(role_id)
    permissions = [p for p in data.permissions]

    rd = RoleRead.model_validate(data)
    rd.permissions = permissions
    return ResponseSchema[RoleRead](data=rd)


# GET /api/v1/roles  角色列表（已登录）
@router.get("/", response_model=ResponseSchema[list[RoleRead]])
async def get_roles(
    current_user: User = Depends(get_current_user),
    service: RoleService = Depends(get_role_service_with_operator),
):
    data = await service.list_roles()
    return ResponseSchema[list[RoleRead]](data=[RoleRead.model_validate(r) for r in data])


# PUT /api/v1/roles/{role_id}  更新角色（system:role:manage）
@router.put("/{role_id}", response_model=ResponseSchema[RoleRead])
async def update_role(
    request: Request,
    role_id: int,
    role: RoleUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_role_write),
):
    svc = RoleService(db, operator=current_user, ip_address=_client_ip(request))
    data = await svc.update_role(role_id, role)
    return ResponseSchema[RoleRead](data=RoleRead.model_validate(data))


# DELETE /api/v1/roles/{role_id}  删除角色（system:role:manage；内置角色 35002）
@router.delete("/{role_id}", response_model=ResponseSchema[None])
async def delete_role(
    request: Request,
    role_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_role_write),
):
    svc = RoleService(db, operator=current_user, ip_address=_client_ip(request))
    await svc.delete_role(role_id)
    return ResponseSchema[None](data=None)


# PUT /api/v1/roles/{role_id}/permissions  分配权限（system:role:manage）
@router.put("/{role_id}/permissions", response_model=ResponseSchema[RoleRead])
async def update_role_permissions(
    request: Request,
    role_id: int,
    role_permissions: RoleAssignPermissions,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_role_write),
):
    svc = RoleService(db, operator=current_user, ip_address=_client_ip(request))
    data = await svc.assign_permissions(role_id, role_permissions.permission_ids)
    return ResponseSchema[RoleRead](data=RoleRead.model_validate(data))
