from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from src.infra.database import get_db
from src.core.base_schema import ResponseSchema, PageResult
from src.core.deps import PageParams, get_current_user, require_permission
from src.modules.prompt.schema import (
    PromptCreate, PromptUpdate, PromptRead,
    PromptVersionRead, PublishRequest, RollbackRequest,
)
from src.modules.prompt.service import PromptService
from src.modules.user.model import User

router = APIRouter(prefix="/prompts", tags=["Prompt管理"])

# V2 权限码映射（rbac-plan §2.6）：
# 读 → prompt:list；create → prompt:create；edit(PUT) → prompt:edit；
# delete → prompt:delete；publish/rollback → prompt:publish
_prompt_list = require_permission("prompt:list")
_prompt_create = require_permission("prompt:create")
_prompt_edit = require_permission("prompt:edit")
_prompt_delete = require_permission("prompt:delete")
_prompt_publish = require_permission("prompt:publish")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else None


def get_prompt_service(
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user),
) -> PromptService:
    return PromptService(db, current_user=user)


@router.post("", response_model=ResponseSchema[PromptRead], summary="创建Prompt")
async def create_prompt(
    request: Request,
    data: PromptCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_prompt_create),
):
    svc = PromptService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.create_prompt(data, current_user_id=current_user.id)
    return ResponseSchema(data=result)


@router.get("", response_model=ResponseSchema[PageResult[PromptRead]], summary="Prompt列表")
async def list_prompts(
    params: PageParams = Depends(),
    current_user: User = Depends(_prompt_list),
    svc: PromptService = Depends(get_prompt_service),
):
    page_result = await svc.list_prompts(params)
    return ResponseSchema(data=page_result)


@router.get("/{prompt_id}", response_model=ResponseSchema[PromptRead], summary="Prompt详情")
async def get_prompt(
    prompt_id: int,
    current_user: User = Depends(_prompt_list),
    svc: PromptService = Depends(get_prompt_service),
):
    result = await svc.get_prompt(prompt_id)
    return ResponseSchema(data=result)


@router.put("/{prompt_id}", response_model=ResponseSchema[PromptRead], summary="更新Prompt")
async def update_prompt(
    request: Request,
    prompt_id: int,
    data: PromptUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_prompt_edit),
):
    svc = PromptService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.update_prompt(prompt_id, data)
    return ResponseSchema(data=result)


@router.delete("/{prompt_id}", response_model=ResponseSchema, summary="删除Prompt")
async def delete_prompt(
    request: Request,
    prompt_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_prompt_delete),
):
    svc = PromptService(db, current_user=current_user, ip_address=_client_ip(request))
    await svc.delete_prompt(prompt_id)
    return ResponseSchema(message="删除成功")


@router.post("/{prompt_id}/publish", response_model=ResponseSchema[PromptRead], summary="发布新版本")
async def publish_prompt(
    request: Request,
    prompt_id: int,
    data: PublishRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_prompt_publish),
):
    svc = PromptService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.publish(prompt_id, data)
    return ResponseSchema(data=result)


@router.get("/{prompt_id}/versions", response_model=ResponseSchema[list[PromptVersionRead]], summary="版本列表")
async def get_versions(
    prompt_id: int,
    current_user: User = Depends(_prompt_list),
    svc: PromptService = Depends(get_prompt_service),
):
    results = await svc.get_versions(prompt_id)
    return ResponseSchema(data=results)


@router.post("/{prompt_id}/rollback", response_model=ResponseSchema[PromptRead], summary="回滚版本")
async def rollback_prompt(
    request: Request,
    prompt_id: int,
    data: RollbackRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_prompt_publish),
):
    svc = PromptService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.rollback(prompt_id, data)
    return ResponseSchema(data=result)
