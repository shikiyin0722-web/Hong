from fastapi import APIRouter, Depends, UploadFile, File, BackgroundTasks, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.user.model import User
from src.core.deps import get_current_user, require_permission, PageParams
from src.infra.database import get_db
from src.core.base_schema import ResponseSchema, PageResult
from src.modules.knowledge.schema import (
    KnowledgeBaseCreate, KnowledgeBaseUpdate, KnowledgeBaseConfigUpdate, KnowledgeBaseRead,
    DocumentRead, SegmentRead, SegmentUpdate,
    RetrievalTestRequest, RetrievalTestResult,
)
from src.modules.knowledge.service import KnowledgeService
from loguru import logger

router = APIRouter(prefix="/knowledge-bases", tags=["知识库管理"])

# V2 权限码映射（rbac-plan §2.6）：
# 读 → knowledge:list；create → knowledge:create；edit(PUT/文档/分段写) → knowledge:edit；
# delete → knowledge:delete；retrieval-test → knowledge:test
_kb_list = require_permission("knowledge:list")
_kb_create = require_permission("knowledge:create")
_kb_edit = require_permission("knowledge:edit")
_kb_delete = require_permission("knowledge:delete")
_kb_test = require_permission("knowledge:test")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else None


def get_knowledge_service(
    db: AsyncSession = Depends(get_db),
    user: User | None = Depends(get_current_user),
) -> KnowledgeService:
    """读接口注入当前用户（归属校验用）"""
    return KnowledgeService(db, current_user=user)


# ===== 知识库 CRUD =====

@router.post("", response_model=ResponseSchema[KnowledgeBaseRead], summary="创建知识库")
async def create_kb(
    request: Request,
    data: KnowledgeBaseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_kb_create),
):
    svc = KnowledgeService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.create_kb(data, current_user_id=current_user.id)
    return ResponseSchema(data=result)


@router.get("", response_model=ResponseSchema[PageResult[KnowledgeBaseRead]], summary="知识库列表")
async def list_kbs(
    params: PageParams = Depends(),
    current_user: User = Depends(_kb_list),
    svc: KnowledgeService = Depends(get_knowledge_service),
):
    page_result = await svc.list_kbs(params)
    return ResponseSchema(data=page_result)


@router.get("/{kb_id}", response_model=ResponseSchema[KnowledgeBaseRead], summary="知识库详情")
async def get_kb(
    kb_id: int,
    current_user: User = Depends(_kb_list),
    svc: KnowledgeService = Depends(get_knowledge_service),
):
    result = await svc.get_kb(kb_id)
    return ResponseSchema(data=result)


@router.put("/{kb_id}", response_model=ResponseSchema[KnowledgeBaseRead], summary="更新知识库")
async def update_kb(
    request: Request,
    kb_id: int, data: KnowledgeBaseUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_kb_edit),
):
    svc = KnowledgeService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.update_kb(kb_id, data)
    return ResponseSchema(data=result)


@router.put("/{kb_id}/config", response_model=ResponseSchema[KnowledgeBaseRead], summary="更新分段/检索配置")
async def update_kb_config(
    request: Request,
    kb_id: int, data: KnowledgeBaseConfigUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_kb_edit),
):
    svc = KnowledgeService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.update_kb_config(kb_id, data)
    return ResponseSchema(data=result)


@router.delete("/{kb_id}", response_model=ResponseSchema, summary="删除知识库")
async def delete_kb(
    request: Request,
    kb_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_kb_delete),
):
    svc = KnowledgeService(db, current_user=current_user, ip_address=_client_ip(request))
    await svc.delete_kb(kb_id)
    return ResponseSchema(message="删除成功")


# ===== 文档管理 =====

@router.post("/{kb_id}/documents", response_model=ResponseSchema[DocumentRead], summary="上传文档")
async def upload_document(
    request: Request,
    kb_id: int,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(_kb_edit),
):
    svc = KnowledgeService(db, current_user=user, ip_address=_client_ip(request))
    file_bytes = await file.read()
    logger.info(f"上传文档: {file.filename} ({file.content_type})")
    resp = await svc.upload_document(
        kb_id=kb_id,
        file_name=file.filename,
        file_type=file.content_type,
        file_bytes=file_bytes,
        uploader=user.username,
        background_tasks=background_tasks,
    )
    return ResponseSchema(data=resp)


@router.get("/{kb_id}/documents", response_model=ResponseSchema[PageResult[DocumentRead]], summary="文档列表")
async def list_documents(
    kb_id: int,
    params: PageParams = Depends(),
    current_user: User = Depends(_kb_list),
    svc: KnowledgeService = Depends(get_knowledge_service),
):
    page_result = await svc.list_documents(kb_id, params)
    return ResponseSchema(data=page_result)


@router.delete("/{kb_id}/documents/{doc_id}", response_model=ResponseSchema, summary="删除文档")
async def delete_document(
    request: Request,
    kb_id: int, doc_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_kb_edit),
):
    svc = KnowledgeService(db, current_user=current_user, ip_address=_client_ip(request))
    await svc.delete_document(kb_id, doc_id)
    return ResponseSchema(message="删除成功")


@router.post("/{kb_id}/documents/{doc_id}/retry", response_model=ResponseSchema[DocumentRead], summary="重试失败文档")
async def retry_document(
    request: Request,
    kb_id: int, doc_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_kb_edit),
):
    svc = KnowledgeService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.retry_document(kb_id, doc_id, background_tasks)
    return ResponseSchema(data=result)


@router.get("/{kb_id}/documents/{doc_id}/segments", response_model=ResponseSchema[PageResult[SegmentRead]], summary="文档分段列表")
async def list_document_segments(
    kb_id: int, doc_id: int,
    params: PageParams = Depends(),
    current_user: User = Depends(_kb_list),
    svc: KnowledgeService = Depends(get_knowledge_service),
):
    page_result = await svc.list_document_segments(kb_id, doc_id, params)
    return ResponseSchema(data=page_result)


# ===== 分段管理 =====

@router.get("/{kb_id}/segments", response_model=ResponseSchema[PageResult[SegmentRead]], summary="分段列表")
async def list_segments(
    kb_id: int,
    params: PageParams = Depends(),
    current_user: User = Depends(_kb_list),
    svc: KnowledgeService = Depends(get_knowledge_service),
):
    page_result = await svc.list_segments(kb_id, params)
    return ResponseSchema(data=page_result)


@router.put("/{kb_id}/segments/{seg_id}", response_model=ResponseSchema[SegmentRead], summary="编辑分段")
async def update_segment(
    request: Request,
    kb_id: int, seg_id: int, data: SegmentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_kb_edit),
):
    svc = KnowledgeService(db, current_user=current_user, ip_address=_client_ip(request))
    result = await svc.update_segment(kb_id, seg_id, data)
    return ResponseSchema(data=result)


@router.delete("/{kb_id}/segments/{seg_id}", response_model=ResponseSchema, summary="删除分段")
async def delete_segment(
    request: Request,
    kb_id: int, seg_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_kb_edit),
):
    svc = KnowledgeService(db, current_user=current_user, ip_address=_client_ip(request))
    await svc.delete_segment(kb_id, seg_id)
    return ResponseSchema(message="删除成功")


@router.post("/{kb_id}/retrieval-test", response_model=ResponseSchema[list[RetrievalTestResult]], summary="检索测试")
async def retrieval_test(
    request: Request,
    kb_id: int, data: RetrievalTestRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(_kb_test),
):
    svc = KnowledgeService(db, current_user=current_user, ip_address=_client_ip(request))
    results = await svc.retrieval_test(kb_id, data)
    return ResponseSchema(data=results)
