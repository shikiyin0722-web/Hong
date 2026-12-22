from pydantic import BaseModel
from datetime import datetime


class AuditLogRead(BaseModel):
    """审计日志（V2 新增）"""
    id: int
    user_id: int | None
    username: str | None
    action: str
    module: str
    target_id: int | None
    detail: str | None
    ip_address: str | None
    created_at: datetime

    model_config = {"from_attributes": True}
