import json
from sqlalchemy.ext.asyncio import AsyncSession
from src.core.base_schema import PageResult
from src.core.deps import PageParams
from src.modules.audit.model import AuditLog
from src.modules.audit.repository import AuditLogRepository
from src.modules.audit.schema import AuditLogRead
from src.modules.user.model import User
from datetime import datetime


class AuditService:
    def __init__(self, db: AsyncSession):
        self.repo = AuditLogRepository(db)

    async def record(
        self,
        operator: User | None,
        action: str,
        module: str,
        target_id: int | None = None,
        detail: str | dict | None = None,
        ip_address: str | None = None,
    ) -> AuditLog:
        """追加写一条审计日志（登录成败、系统管理写操作、业务资源删除）"""
        if isinstance(detail, dict):
            detail = json.dumps(detail, ensure_ascii=False)
        log = AuditLog(
            user_id=operator.id if operator else None,
            username=operator.username if operator else None,
            action=action,
            module=module,
            target_id=target_id,
            detail=detail,
            ip_address=ip_address,
        )
        return await self.repo.create(log)

    async def query_page(
        self,
        params: PageParams,
        username: str | None = None,
        module: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> PageResult[AuditLogRead]:
        items, total = await self.repo.query_page(
            offset=params.offset,
            limit=params.page_size,
            username=username,
            module=module,
            start=start,
            end=end,
        )
        return PageResult(
            items=[AuditLogRead.model_validate(i) for i in items],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )
