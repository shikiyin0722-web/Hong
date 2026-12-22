from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from src.infra.database import get_db
from src.core.base_schema import ResponseSchema, PageResult
from src.core.deps import PageParams, get_current_user, require_permission
from src.modules.provider.schema import ProviderCreate, ProviderUpdate, ProviderRead
from src.modules.provider.service import ProviderService
from src.modules.user.model import User

router = APIRouter(prefix="/providers", tags=["模型供应商"])

# V2 权限码映射：provider 归 model 模块（rbac-plan §2.6）。
# 读 → model:list；create → model:create；edit(PUT) → model:edit；
# delete → model:delete；test_connection → model:edit（偏离项：计划未单列，按资源实例写操作挂 model:edit）
_provider_list = require_permission("model:list")
_provider_create = require_permission("model:create")
_provider_edit = require_permission("model:edit")
_provider_delete = require_permission("model:delete")


# 依赖注入：每次请求创建一个 ProviderService 实例
def get_provider_service(db: AsyncSession = Depends(get_db)) -> ProviderService:
    return ProviderService(db)


@router.post("", response_model=ResponseSchema[ProviderRead], summary="创建供应商")
async def create_provider(
    data: ProviderCreate,
    current_user: User = Depends(_provider_create),
    svc: ProviderService = Depends(get_provider_service),
):
    provider = await svc.create_provider(data)
    return ResponseSchema(data=ProviderRead.model_validate(provider))


@router.get("", response_model=ResponseSchema[PageResult[ProviderRead]], summary="供应商列表")
async def list_providers(
    params: PageParams = Depends(),
    current_user: User = Depends(_provider_list),
    svc: ProviderService = Depends(get_provider_service),
):
    page_result = await svc.list_providers(params)
    return ResponseSchema(data=page_result)


@router.get("/{provider_id}", response_model=ResponseSchema[ProviderRead], summary="供应商详情")
async def get_provider(
    provider_id: int,
    current_user: User = Depends(_provider_list),
    svc: ProviderService = Depends(get_provider_service),
):
    provider = await svc.get_provider(provider_id)
    return ResponseSchema(data=ProviderRead.model_validate(provider))


@router.put("/{provider_id}", response_model=ResponseSchema[ProviderRead], summary="更新供应商")
async def update_provider(
    provider_id: int,
    data: ProviderUpdate,
    current_user: User = Depends(_provider_edit),
    svc: ProviderService = Depends(get_provider_service),
):
    provider = await svc.update_provider(provider_id, data)
    return ResponseSchema(data=ProviderRead.model_validate(provider))


@router.delete("/{provider_id}", response_model=ResponseSchema, summary="删除供应商")
async def delete_provider(
    provider_id: int,
    current_user: User = Depends(_provider_delete),
    svc: ProviderService = Depends(get_provider_service),
):
    await svc.delete_provider(provider_id)
    return ResponseSchema(message="删除成功")


@router.post("/{provider_id}/test", response_model=ResponseSchema[dict], summary="测试连接")
async def test_connection(
    provider_id: int,
    current_user: User = Depends(_provider_edit),
    svc: ProviderService = Depends(get_provider_service),
):
    result = await svc.test_connection(provider_id)
    return ResponseSchema(data=result)
