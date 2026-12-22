from datetime import datetime
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from src.core.base_repository import BaseRepository
from src.modules.audit.model import AuditLog


class AuditLogRepository(BaseRepository[AuditLog]):
    SEARCH_FIELDS = ["username", "module", "action"]

    def __init__(self, db: AsyncSession):
        super().__init__(AuditLog, db)

    async def create(self, log: AuditLog) -> AuditLog:
        """审计日志追加写"""
        self.db.add(log)
        await self.db.flush()
        await self.db.refresh(log)
        return log

    async def query_page(
        self,
        offset: int,
        limit: int,
        username: str | None,
        module: str | None,
        start: datetime | None,
        end: datetime | None,
    ) -> tuple[list[AuditLog], int]:
        """按 username/module/时间范围 分页筛选（倒序，最新在前）"""
        stmt = select(AuditLog)
        if username:
            stmt = stmt.where(AuditLog.username.like(f"%{username}%"))
        if module:
            stmt = stmt.where(AuditLog.module == module)
        if start:
            stmt = stmt.where(AuditLog.created_at >= start)
        if end:
            stmt = stmt.where(AuditLog.created_at <= end)

        total = (await self.db.execute(
            select(func.count()).select_from(stmt.subquery())
        )).scalar_one()

        stmt = stmt.order_by(AuditLog.id.desc()).offset(offset).limit(limit)
        items = list((await self.db.execute(stmt)).scalars().all())
        return items, total
