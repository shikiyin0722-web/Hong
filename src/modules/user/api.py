from src.core.deps import PageParams, get_current_user, require_permission, _load_user_permission_codes
from src.modules.role.schema import RoleRead
from src.modules.user.model import User
from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from src.infra.database import get_db
from src.core.base_schema import ResponseSchema, PageResult
from src.modules.user.schema import (
    UserCreate, UserRead, UserAssignRoles, UserWithRolesRead, UserMeRead,
)
from src.modules.user.service import UserService
from src.modules.role.repository import RoleRepository

router = APIRouter(prefix="/users", tags=["User"])

# 写接口统一依赖：登录 + system:user:manage
_user_write = require_permission("system:user:manage")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else None


# 依赖注入 UserService（读/系统级用）
def get_user_service(db: AsyncSession = Depends(get_db)) -> UserService:
    return UserService(db)


# POST /users  创建用户（登录 + system:user:manage；密码 ≥ 8）
@router.post("", response_model=ResponseSchema[UserRead], summary="创建用户")
async def create_user(
    request: Request,
    data: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_user_write),
):
    svc = UserService(db, operator=current_user, ip_address=_client_ip(request))
    user = await svc.create_user(data)
    return ResponseSchema(data=UserRead.model_validate(user))


# GET /users/search  分页搜索用户（已登录）
@router.get("/search", response_model=ResponseSchema[PageResult[UserRead]], summary="分页搜索用户")
async def list_search_results(
    svc: UserService = Depends(get_user_service),
    current_user: User = Depends(get_current_user),
    params: PageParams = Depends(),
):
    """分页搜索权限"""
    users, total_count = await svc.search_page(params.offset, params.page_size, params.keyword)

    # 列表推导式
    users = [UserRead.model_validate(p) for p in users]
    page_result =  PageResult(
        items=users,
        total=total_count,
        page=params.page,
        page_size=params.page_size,
    )
    return ResponseSchema(data=page_result)


# GET /users/me  当前登录用户信息 + 角色 + 权限码（V2 扩展；已登录即可）
@router.get("/me", response_model=ResponseSchema[UserMeRead], summary="获取当前登录用户信息")
async def get_current_user_info(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 超管 permission_codes = ["*"]（前端通配）；否则为角色权限并集
    if current_user.is_superuser:
        permission_codes: list[str] = ["*"]
    else:
        codes = await _load_user_permission_codes(current_user, db)
        # 隐式 list 兜底，与 require_permission 判定口径一致
        allowed = set(codes)
        for c in codes:
            if not c.startswith("system:"):
                allowed.add(f"{c.split(':', 1)[0]}:list")
        permission_codes = sorted(allowed)

    me = UserMeRead(
        user=UserRead.model_validate(current_user),
        roles=[RoleRead.model_validate(r) for r in (current_user.roles or [])],
        permission_codes=permission_codes,
    )
    return ResponseSchema(data=me)


# GET /users/{user_id}  用户详情（已登录）
@router.get("/{user_id}", response_model=ResponseSchema[UserWithRolesRead])
async def get_user(
    user_id: int,
    current_user: User = Depends(get_current_user),
    svc: UserService = Depends(get_user_service),
):
    user = await svc.get_user(user_id)
    return ResponseSchema(data=UserWithRolesRead.model_validate(user))


# GET /users  用户列表（已登录）
@router.get("", response_model=ResponseSchema[list[UserRead]])
async def list_users(
    offset: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_user),
    svc: UserService = Depends(get_user_service),
):
    users = await svc.list_users(offset, limit)
    return ResponseSchema(data=[UserRead.model_validate(u) for u in users])


# PUT /api/v1/users/{user_id}/roles  给用户分配角色（system:user:manage）
@router.put("/{user_id}/roles", response_model=ResponseSchema[UserWithRolesRead])
async def user_assign_roles(
    request: Request,
    user_id: int,
    roles: UserAssignRoles,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_user_write),
):
    svc = UserService(db, operator=current_user, ip_address=_client_ip(request))
    user = await svc.assign_roles(user_id, roles.role_ids)
    return ResponseSchema(data=UserWithRolesRead.model_validate(user))


# GET /api/v1/users/{user_id}/roles  查看用户的角色列表（已登录）
@router.get("/{user_id}/roles", response_model=ResponseSchema[list[RoleRead]])
async def get_user_roles_list(
    user_id: int,
    current_user: User = Depends(get_current_user),
    svc: UserService = Depends(get_user_service),
):
    user = await svc.get_user_with_roles(user_id)
    if user.roles:
        return ResponseSchema(data=[RoleRead.model_validate(r) for r in user.roles])
    return ResponseSchema(data=[])


# DELETE /api/v1/users/{user_id}  删除用户（system:user:manage）
@router.delete("/{user_id}", response_model=ResponseSchema[bool])
async def delete_user(
    request: Request,
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_user_write),
):
    svc = UserService(db, operator=current_user, ip_address=_client_ip(request))
    await svc.delete_user(user_id)
    return ResponseSchema()
