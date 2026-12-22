from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from src.infra.database import get_db
from src.core.base_schema import ResponseSchema, PageResult
from src.core.deps import PageParams, get_current_user, require_permission
from src.modules.tool.schema import (
    ToolCreate, ToolUpdate, ToolRead,
    ToolTestRequest, ToolTestResponse,
)
from src.modules.tool.service import ToolService
from src.modules.user.model import User

router = APIRouter(prefix="/tools", tags=["工具管理"])

# V2 权限码映射（rbac-plan §2.6）：
# 读 → tool:list；create → tool:create；edit/enable/disable → tool:edit；
# delete → tool:delete；test → tool:test
_tool_list = require_permission("tool:list")
_tool_create = require_permission("tool:create")
_tool_edit = require_permission("tool:edit")
_tool_delete = require_permission("tool:delete")
_tool_test = require_permission("tool:test")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else None


def get_tool_service(
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user),
) -> ToolService:
    """读接口注入当前用户（归属校验用）"""
    return ToolService(db, current_user=user)


@router.post("", response_model=ResponseSchema[ToolRead], summary="注册工具")
async def create_tool(
    request: Request,
    data: ToolCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_tool_create),
):
    svc = ToolService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.create_tool(data, current_user_id=current_user.id)
    return ResponseSchema(data=result)


@router.get("", response_model=ResponseSchema[PageResult[ToolRead]], summary="工具列表")
async def list_tools(
    params: PageParams = Depends(),
    current_user: User = Depends(_tool_list),
    svc: ToolService = Depends(get_tool_service),
):
    page_result = await svc.list_tools(params)
    return ResponseSchema(data=page_result)


@router.get("/{tool_id}", response_model=ResponseSchema[ToolRead], summary="工具详情")
async def get_tool(
    tool_id: int,
    current_user: User = Depends(_tool_list),
    svc: ToolService = Depends(get_tool_service),
):
    result = await svc.get_tool(tool_id)
    return ResponseSchema(data=result)


@router.put("/{tool_id}", response_model=ResponseSchema[ToolRead], summary="更新工具")
async def update_tool(
    request: Request,
    tool_id: int, data: ToolUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_tool_edit),
):
    svc = ToolService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.update_tool(tool_id, data)
    return ResponseSchema(data=result)


@router.delete("/{tool_id}", response_model=ResponseSchema, summary="删除工具")
async def delete_tool(
    request: Request,
    tool_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_tool_delete),
):
    svc = ToolService(db, current_user=current_user, ip_address=_client_ip(request))
    await svc.delete_tool(tool_id)
    return ResponseSchema(message="删除成功")


@router.post("/{tool_id}/enable", response_model=ResponseSchema[ToolRead], summary="启用工具")
async def enable_tool(
    request: Request,
    tool_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_tool_edit),
):
    svc = ToolService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.enable_tool(tool_id)
    return ResponseSchema(data=result)


@router.post("/{tool_id}/disable", response_model=ResponseSchema[ToolRead], summary="禁用工具")
async def disable_tool(
    request: Request,
    tool_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_tool_edit),
):
    svc = ToolService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.disable_tool(tool_id)
    return ResponseSchema(data=result)


@router.post("/{tool_id}/test", response_model=ResponseSchema[ToolTestResponse], summary="测试工具")
async def test_tool(
    request: Request,
    tool_id: int, data: ToolTestRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_tool_test),
):
    svc = ToolService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.test_tool(tool_id, data)
    return ResponseSchema(data=result)
