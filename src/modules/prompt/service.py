from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from src.core.exceptions import BizException
from src.core.base_schema import PageResult
from src.core.deps import PageParams
from src.modules.prompt.model import Prompt, PromptVersion
from src.modules.prompt.repository import PromptRepository, PromptVersionRepository
from src.modules.prompt.schema import (
    PromptCreate, PromptUpdate, PromptRead,
    PromptVersionRead, PublishRequest, RollbackRequest,
)
from src.modules.user.model import User
from src.modules.audit.service import AuditService


class PromptService:
    # V2 对象归属校验失败码
    ERR_FORBIDDEN_RESOURCE = 40302

    def __init__(self, db: AsyncSession, current_user: User | None = None, ip_address: str | None = None):
        self.repo = PromptRepository(db)
        self.version_repo = PromptVersionRepository(db)
        self.current_user = current_user
        self.ip_address = ip_address
        self.audit = AuditService(db)

    async def _assert_owner(self, prompt: Prompt) -> None:
        """created_by IS NULL（公共资源）放行；写操作非 owner 且非超管 → 40302"""
        if self.current_user is None:
            return
        if self.current_user.is_superuser:
            return
        if prompt.created_by is None:
            return
        if prompt.created_by != self.current_user.id:
            raise BizException(code=self.ERR_FORBIDDEN_RESOURCE, message="无权限操作该资源")

    def _to_read(self, prompt: Prompt) -> PromptRead:
        return PromptRead(
            id=prompt.id,
            name=prompt.name,
            description=prompt.description,
            category=prompt.category,
            tags=prompt.tags or [],
            content=prompt.content,
            variables=prompt.variables or [],
            version=prompt.version,
            status=prompt.status,
            created_by=prompt.created_by,
        )

    async def create_prompt(self, data: PromptCreate, current_user_id: int | None = None) -> PromptRead:
        prompt = Prompt(
            name=data.name,
            description=data.description,
            category=data.category,
            tags=data.tags,
            content=data.content,
            variables=[v.model_dump() for v in data.variables],
            version="v0.1",
            status="draft",
            created_by=current_user_id,
        )
        prompt = await self.repo.create(prompt)
        return self._to_read(prompt)

    async def get_prompt(self, prompt_id: int) -> PromptRead:
        prompt = await self.repo.get_by_id(prompt_id)
        if not prompt:
            raise BizException(code=42001, message="Prompt 不存在")
        return self._to_read(prompt)

    async def list_prompts(self, params: PageParams) -> PageResult[PromptRead]:
        """分页查询 Prompt 列表（读路径：不做归属裁剪）"""
        items, total = await self.repo.search_page(
            offset=params.offset,
            limit=params.page_size,
            keyword=params.keyword,
        )
        return PageResult(
            items=[self._to_read(p) for p in items],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    async def update_prompt(self, prompt_id: int, data: PromptUpdate) -> PromptRead:
        prompt = await self.repo.get_by_id(prompt_id)
        if not prompt:
            raise BizException(code=42001, message="Prompt 不存在")
        # V2 写操作归属校验
        await self._assert_owner(prompt)

        if data.name is not None:
            prompt.name = data.name
        if data.description is not None:
            prompt.description = data.description
        if data.category is not None:
            prompt.category = data.category
        if data.tags is not None:
            prompt.tags = data.tags
        if data.content is not None:
            prompt.content = data.content
        if data.variables is not None:
            prompt.variables = [v.model_dump() for v in data.variables]

        prompt = await self.repo.update(prompt)
        return self._to_read(prompt)

    async def delete_prompt(self, prompt_id: int) -> None:
        prompt = await self.repo.get_by_id(prompt_id)
        if not prompt:
            raise BizException(code=42001, message="Prompt 不存在")
        # V2 写操作归属校验
        await self._assert_owner(prompt)
        await self.repo.delete_by_id(prompt_id)
        # 业务资源删除 → 审计（module=prompt）
        await self.audit.record(
            self.current_user, "delete", "prompt", target_id=prompt_id,
            detail={"name": prompt.name}, ip_address=self.ip_address,
        )

    async def publish(
        self, prompt_id: int, data: PublishRequest
    ) -> PromptRead:
        """发布新版本（V2 写操作归属校验）"""
        prompt = await self.repo.get_by_id(prompt_id)
        if not prompt:
            raise BizException(code=42001, message="Prompt 不存在")
        await self._assert_owner(prompt)

        # 1. 计算新版本号
        new_version = self._next_version(prompt.version)

        # 2. 将旧版本的 is_current 设为 False
        await self.version_repo.clear_current(prompt_id)

        # 3. 创建版本快照
        version = PromptVersion(
            prompt_id=prompt_id,
            version=new_version,
            content=prompt.content,
            changelog=data.changelog,
            is_current=True,
            published_by=self.current_user.username if self.current_user else None,
            published_at=datetime.now(),
        )
        await self.version_repo.create(version)

        # 4. 更新 Prompt 主表
        prompt.version = new_version
        prompt.status = "published"
        prompt = await self.repo.update(prompt)

        return self._to_read(prompt)

    async def get_versions(self, prompt_id: int) -> list[PromptVersionRead]:
        """获取版本列表（读路径）"""
        versions = await self.version_repo.get_versions_by_prompt(prompt_id)
        return [PromptVersionRead.model_validate(v) for v in versions]

    async def rollback(self, prompt_id: int, data: RollbackRequest) -> PromptRead:
        """回滚到指定版本（V2 写操作归属校验）"""
        prompt = await self.repo.get_by_id(prompt_id)
        if not prompt:
            raise BizException(code=42001, message="Prompt 不存在")
        await self._assert_owner(prompt)

        # 1. 查找目标版本
        target_version = await self.version_repo.get_by_id(data.version_id)
        if not target_version or target_version.prompt_id != prompt_id:
            raise BizException(code=42002, message="版本不存在")

        # 2. 用目标版本的内容覆盖当前内容
        prompt.content = target_version.content
        prompt.version = target_version.version

        # 3. 更新 is_current 标记
        await self.version_repo.clear_current(prompt_id)
        target_version.is_current = True
        await self.version_repo.update(target_version)

        prompt = await self.repo.update(prompt)
        return self._to_read(prompt)

    @staticmethod
    def _next_version(current: str) -> str:
        """版本号递增：v1.2 → v1.3"""
        try:
            prefix = current[0]  # "v"
            parts = current[1:].split(".")
            major, minor = int(parts[0]), int(parts[1])
            return f"{prefix}{major}.{minor + 1}"
        except (IndexError, ValueError):
            return "v1.0"
