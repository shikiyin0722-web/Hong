from sqlalchemy import String, Index
from sqlalchemy.orm import Mapped, mapped_column
from src.core.base_model import BaseModel

class Permission(BaseModel):
    __tablename__ = "permissions"
    code: Mapped[str] = mapped_column(String(100), unique=True, comment="权限编码")
    name: Mapped[str] = mapped_column(String(100),  comment="权限名称")
    description: Mapped[str] = mapped_column(String(200), nullable=True, comment="权限描述")
    module: Mapped[str | None] = mapped_column(
        String(50), nullable=True, index=True,
        comment="模块分组（遗留种子码为 NULL）"
    )
