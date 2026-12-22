import time
from sqlalchemy.ext.asyncio import AsyncSession
from src.core.exceptions import BizException
from src.core.base_schema import PageResult
from src.core.deps import PageParams
from src.modules.tool.model import Tool
from src.modules.tool.repository import ToolRepository
from src.modules.tool.schema import (
    ToolCreate, ToolUpdate, ToolRead,
    ToolTestRequest, ToolTestResponse,
)
from src.modules.user.model import User
from src.modules.audit.service import AuditService


class ToolService:
    # V2 对象归属校验失败码
    ERR_FORBIDDEN_RESOURCE = 40302

    def __init__(self, db: AsyncSession, current_user: User | None = None, ip_address: str | None = None):
        self.repo = ToolRepository(db)
        self.current_user = current_user
        self.ip_address = ip_address
        self.audit = AuditService(db)

    async def _assert_owner(self, tool: Tool) -> None:
        """created_by IS NULL（公共资源）放行；写操作非 owner 且非超管 → 40302"""
        if self.current_user is None:
            return
        if self.current_user.is_superuser:
            return
        if tool.created_by is None:
            return
        if tool.created_by != self.current_user.id:
            raise BizException(code=self.ERR_FORBIDDEN_RESOURCE, message="无权限操作该资源")

    def _to_read(self, tool: Tool) -> ToolRead:
        return ToolRead(
            id=tool.id,
            name=tool.name,
            description=tool.description,
            type=tool.type,
            status=tool.status,
            config=tool.config,
            function_definition=tool.function_definition,
            call_count_7d=tool.call_count_7d,
            success_rate=float(tool.success_rate),
            avg_latency=tool.avg_latency,
            created_by=tool.created_by,
        )

    async def create_tool(self, data: ToolCreate, current_user_id: int | None = None) -> ToolRead:
        existing = await self.repo.get_by_name(data.name)
        if existing:
            raise BizException(code=44001, message=f"工具 '{data.name}' 已存在")

        tool = Tool(
            name=data.name,
            description=data.description,
            type=data.type,
            config=data.config,
            function_definition=data.function_definition.model_dump() if data.function_definition else None,
            status="disabled",
            created_by=current_user_id,
        )
        tool = await self.repo.create(tool)
        return self._to_read(tool)

    async def get_tool(self, tool_id: int) -> ToolRead:
        tool = await self.repo.get_by_id(tool_id)
        if not tool:
            raise BizException(code=44002, message="工具不存在")
        return self._to_read(tool)

    async def list_tools(self, params: PageParams) -> PageResult[ToolRead]:
        """分页查询工具列表（读路径：不做归属裁剪）"""
        items, total = await self.repo.search_page(
            offset=params.offset,
            limit=params.page_size,
            keyword=params.keyword,
        )
        return PageResult(
            items=[self._to_read(t) for t in items],
            total=total,
            page=params.page,
            page_size=params.page_size,
        )

    async def update_tool(self, tool_id: int, data: ToolUpdate) -> ToolRead:
        tool = await self.repo.get_by_id(tool_id)
        if not tool:
            raise BizException(code=44002, message="工具不存在")
        # V2 写操作归属校验
        await self._assert_owner(tool)

        if data.name is not None:
            tool.name = data.name
        if data.description is not None:
            tool.description = data.description
        if data.config is not None:
            tool.config = data.config
        if data.function_definition is not None:
            tool.function_definition = data.function_definition.model_dump()

        tool = await self.repo.update(tool)
        return self._to_read(tool)

    async def delete_tool(self, tool_id: int) -> None:
        tool = await self.repo.get_by_id(tool_id)
        if not tool:
            raise BizException(code=44002, message="工具不存在")
        # V2 写操作归属校验
        await self._assert_owner(tool)
        await self.repo.delete_by_id(tool_id)
        # 业务资源删除 → 审计（module=tool）
        await self.audit.record(
            self.current_user, "delete", "tool", target_id=tool_id,
            detail={"name": tool.name}, ip_address=self.ip_address,
        )

    async def enable_tool(self, tool_id: int) -> ToolRead:
        tool = await self.repo.get_by_id(tool_id)
        if not tool:
            raise BizException(code=44002, message="工具不存在")
        # V2 写操作归属校验
        await self._assert_owner(tool)
        tool.status = "enabled"
        tool = await self.repo.update(tool)
        return self._to_read(tool)

    async def disable_tool(self, tool_id: int) -> ToolRead:
        tool = await self.repo.get_by_id(tool_id)
        if not tool:
            raise BizException(code=44002, message="工具不存在")
        # V2 写操作归属校验
        await self._assert_owner(tool)
        tool.status = "disabled"
        tool = await self.repo.update(tool)
        return self._to_read(tool)

    async def test_tool(self, tool_id: int, data: ToolTestRequest) -> ToolTestResponse:
        """测试工具执行（V2 写操作归属校验；权限码 tool:test）"""
        tool = await self.repo.get_by_id(tool_id)
        if not tool:
            raise BizException(code=44002, message="工具不存在")
        await self._assert_owner(tool)

        start = time.time()
        try:
            # TODO: 根据 tool.type 执行不同的测试逻辑
            # if tool.type == "http_api":
            #     result = await self._test_http_api(tool, data.input)
            # elif tool.type == "custom_function":
            #     result = await self._test_custom_function(tool, data.input)

            latency = int((time.time() - start) * 1000)
            return ToolTestResponse(
                success=True,
                output={"message": "测试成功", "input": data.input},
                latency_ms=latency,
            )
        except Exception as e:
            latency = int((time.time() - start) * 1000)
            return ToolTestResponse(
                success=False,
                error=str(e),
                latency_ms=latency,
            )
