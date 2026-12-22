from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, String, Text, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from src.core.base_model import Base


class AuditLog(Base):
    """审计日志表（追加写日志：仅 created_at，无 updated_at）"""
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True, autoincrement=True,
    )
    user_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True, comment="操作者用户ID（登录失败/未知用户时可空）",
    )
    username: Mapped[str | None] = mapped_column(
        String(100), nullable=True,
        comment="操作者用户名（冗余快照，用户删除后仍可追溯）",
    )
    action: Mapped[str] = mapped_column(
        String(50), comment="操作类型：login_success/login_fail/create/update/delete"
    )
    module: Mapped[str] = mapped_column(
        String(50),
        comment="模块：auth/user/role/permission/agent/model/prompt/knowledge/tool",
    )
    target_id: Mapped[int | None] = mapped_column(
        BigInteger, nullable=True, comment="操作对象ID（资源ID，可空）"
    )
    detail: Mapped[str | None] = mapped_column(Text, nullable=True, comment="详情（JSON 文本）")
    ip_address: Mapped[str | None] = mapped_column(
        String(64), nullable=True, comment="来源IP"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False, comment="发生时间",
    )
