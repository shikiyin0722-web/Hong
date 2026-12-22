from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from src.infra.database import get_db
from src.core.base_schema import ResponseSchema, PageResult
from src.core.deps import PageParams, get_current_user, require_permission
from src.modules.agent.schema import (
    AgentCreate, AgentUpdate, AgentRead,
    AgentVersionRead, PublishRequest, RollbackRequest,
)
from src.modules.agent.service import AgentService
from src.modules.user.model import User

router = APIRouter(prefix="/agents", tags=["Agent管理"])

# V2 权限码映射（rbac-plan §2.6）：
# 读 → agent:list（隐式兜底）；create → agent:create；edit(PUT) → agent:edit；
# delete → agent:delete；publish/rollback → agent:publish；
# start/stop 未列入计划映射 → 按资源实例写操作挂 agent:edit（偏离项记录）
_agent_list = require_permission("agent:list")
_agent_create = require_permission("agent:create")
_agent_edit = require_permission("agent:edit")
_agent_delete = require_permission("agent:delete")
_agent_publish = require_permission("agent:publish")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else None


def get_agent_service(
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user),
) -> AgentService:
    """读接口注入当前用户（归属校验用）"""
    return AgentService(db, current_user=user)


@router.post("", response_model=ResponseSchema[AgentRead], summary="创建Agent")
async def create_agent(
    request: Request,
    data: AgentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_agent_create),
):
    # 归属：creator = 当前登录用户 id
    svc = AgentService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.create_agent(data, current_user_id=current_user.id)
    return ResponseSchema(data=result)


@router.get("", response_model=ResponseSchema[PageResult[AgentRead]], summary="Agent列表")
async def list_agents(
    params: PageParams = Depends(),
    current_user: User = Depends(_agent_list),
    svc: AgentService = Depends(get_agent_service),
):
    page_result = await svc.list_agents(params)
    return ResponseSchema(data=page_result)


@router.get("/{agent_id}", response_model=ResponseSchema[AgentRead], summary="Agent详情")
async def get_agent(
    agent_id: int,
    current_user: User = Depends(_agent_list),
    svc: AgentService = Depends(get_agent_service),
):
    result = await svc.get_agent(agent_id)
    return ResponseSchema(data=result)


@router.put("/{agent_id}", response_model=ResponseSchema[AgentRead], summary="更新Agent")
async def update_agent(
    request: Request,
    agent_id: int, data: AgentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_agent_edit),
):
    result = await AgentService(
        db, current_user=current_user, ip_address=_client_ip(request)
    ).update_agent(agent_id, data)
    return ResponseSchema(data=result)


@router.delete("/{agent_id}", response_model=ResponseSchema, summary="删除Agent")
async def delete_agent(
    request: Request,
    agent_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_agent_delete),
):
    await AgentService(
        db, current_user=current_user, ip_address=_client_ip(request)
    ).delete_agent(agent_id)
    return ResponseSchema(message="删除成功")


@router.post("/{agent_id}/start", response_model=ResponseSchema[AgentRead], summary="启动Agent")
async def start_agent(
    request: Request,
    agent_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_agent_edit),
):
    result = await AgentService(
        db, current_user=current_user, ip_address=_client_ip(request)
    ).start_agent(agent_id)
    return ResponseSchema(data=result)


@router.post("/{agent_id}/stop", response_model=ResponseSchema[AgentRead], summary="停止Agent")
async def stop_agent(
    request: Request,
    agent_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_agent_edit),
):
    result = await AgentService(
        db, current_user=current_user, ip_address=_client_ip(request)
    ).stop_agent(agent_id)
    return ResponseSchema(data=result)


@router.post("/{agent_id}/publish", response_model=ResponseSchema[AgentRead], summary="发布版本")
async def publish_agent(
    request: Request,
    agent_id: int, data: PublishRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_agent_publish),
):
    result = await AgentService(
        db, current_user=current_user, ip_address=_client_ip(request)
    ).publish(agent_id, data, current_user_id=current_user.id)
    return ResponseSchema(data=result)


@router.get("/{agent_id}/versions", response_model=ResponseSchema[list[AgentVersionRead]], summary="版本列表")
async def get_versions(
    agent_id: int,
    current_user: User = Depends(_agent_list),
    svc: AgentService = Depends(get_agent_service),
):
    results = await svc.get_versions(agent_id)
    return ResponseSchema(data=results)


@router.post("/{agent_id}/rollback", response_model=ResponseSchema[AgentRead], summary="回滚版本")
async def rollback_agent(
    request: Request,
    agent_id: int, data: RollbackRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_agent_publish),
):
    result = await AgentService(
        db, current_user=current_user, ip_address=_client_ip(request)
    ).rollback(agent_id, data)
    return ResponseSchema(data=result)
