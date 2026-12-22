from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.base_schema import ResponseSchema, PageResult
from src.core.deps import PageParams, require_permission
from src.infra.database import get_db
from src.modules.audit.schema import AuditLogRead
from src.modules.audit.service import AuditService
from src.modules.user.model import User

router = APIRouter(prefix="/audit-logs", tags=["审计日志"])


def get_audit_service(db: AsyncSession = Depends(get_db)) -> AuditService:
    return AuditService(db)


# GET /api/v1/audit-logs  登录 + system:audit:view（读也需权限码）
@router.get("", response_model=ResponseSchema[PageResult[AuditLogRead]], summary="分页查询审计日志")
async def list_audit_logs(
    svc: AuditService = Depends(get_audit_service),
    params: PageParams = Depends(),
    current_user: User = Depends(require_permission("system:audit:view")),
    username: str | None = Query(None, description="按操作者用户名筛选"),
    module: str | None = Query(None, description="按模块筛选"),
    start: datetime | None = Query(None, description="起始时间（含）"),
    end: datetime | None = Query(None, description="结束时间（含）"),
):
    page_result = await svc.query_page(
        params, username=username, module=module, start=start, end=end
    )
    return ResponseSchema(data=page_result)
