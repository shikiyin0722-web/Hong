from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from src.infra.database import get_db
from src.core.base_schema import ResponseSchema, PageResult
from src.core.deps import PageParams, get_current_user, require_permission
from src.modules.model.schema import ModelCreate, ModelUpdate, ModelRead
from src.modules.model.service import ModelService
from src.modules.user.model import User

router = APIRouter(prefix="/models", tags=["模型管理"])

# V2 权限码映射（model 模块）：读 → model:list；create → model:create；
# edit(PUT) → model:edit；delete → model:delete
_model_list = require_permission("model:list")
_model_create = require_permission("model:create")
_model_edit = require_permission("model:edit")
_model_delete = require_permission("model:delete")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else None


def get_model_service(
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user),
) -> ModelService:
    return ModelService(db, current_user=user)


@router.post("", response_model=ResponseSchema[ModelRead], summary="添加模型")
async def create_model(
    request: Request,
    data: ModelCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_model_create),
):
    svc = ModelService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.create_model(data, current_user_id=current_user.id)
    return ResponseSchema(data=result)


@router.get("", response_model=ResponseSchema[PageResult[ModelRead]], summary="模型列表")
async def list_models(
    params: PageParams = Depends(),
    provider_id: int | None = Query(None, description="按供应商筛选"),
    current_user: User = Depends(_model_list),
    svc: ModelService = Depends(get_model_service),
):
    page_result = await svc.list_models(params, provider_id)
    return ResponseSchema(data=page_result)


@router.get("/{model_id}", response_model=ResponseSchema[ModelRead], summary="模型详情")
async def get_model(
    model_id: int,
    current_user: User = Depends(_model_list),
    svc: ModelService = Depends(get_model_service),
):
    result = await svc.get_model(model_id)
    return ResponseSchema(data=result)


@router.put("/{model_id}", response_model=ResponseSchema[ModelRead], summary="更新模型")
async def update_model(
    request: Request,
    model_id: int,
    data: ModelUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_model_edit),
):
    svc = ModelService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.update_model(model_id, data)
    return ResponseSchema(data=result)


@router.delete("/{model_id}", response_model=ResponseSchema, summary="删除模型")
async def delete_model(
    request: Request,
    model_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_model_delete),
):
    svc = ModelService(db, current_user=current_user, ip_address=_client_ip(request))
    await svc.delete_model(model_id)
    return ResponseSchema(message="删除成功")
