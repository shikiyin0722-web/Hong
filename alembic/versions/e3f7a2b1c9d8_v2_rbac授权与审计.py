"""v2_rbac授权与审计

V2 RBAC 授权与审计数据模型迁移（手工编写，不用 autogenerate）：
- roles 新增 is_system（内置角色标记）
- permissions 新增 module（模块分组）
- audit_logs 新表（仅 created_at，无 updated_at，追加写）
- agents/prompts/knowledge_bases/tools 的 created_by 由 VARCHAR(100) 原地改造为
  BIGINT NULL（FK users.id ON DELETE SET NULL + 索引）；旧值按 users.username 回填，
  未匹配者置 NULL（公共资源）
- models 新增 created_by BIGINT NULL（存量 NULL，公共资源）

Revision ID: e3f7a2b1c9d8
Revises: d858feccac09
Create Date: 2026-12-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'e3f7a2b1c9d8'
down_revision: Union[str, Sequence[str], None] = 'd858feccac09'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _backfill_created_by(table: str) -> None:
    """旧 created_by（用户名）按 users.username 回填为 users.id；查不到 → NULL（公共资源）。
    SQLite 无严格列类型，显式 CAST 保证落库为整型。"""
    op.execute(
        "UPDATE {t} SET created_by = CAST("
        "(SELECT u.id FROM users u WHERE u.username = {t}.created_by) AS INTEGER)".format(t=table)
    )


def _recreate_with_bigint_created_by(table: str) -> None:
    """SQLite 无法原地改列类型，用 batch 重建表；回填完成后自动拷贝数据"""
    with op.batch_alter_table(table, recreate="always") as batch_op:
        # 注意：alembic batch.alter_column 改类型必须用 type_=（SQLAlchemy 2.0 下
        # new_type= 不是该方法的参数，会被 **kw 静默吞掉导致类型不变）
        batch_op.alter_column(
            "created_by",
            type_=sa.BigInteger(),
            nullable=True,
            existing_type=sa.VARCHAR(length=100),
            existing_nullable=True,
            comment="创建者用户ID（V3: VARCHAR(100)→BIGINT，NULL=公共资源）",
        )
        batch_op.create_index(
            f"idx_{table}_created_by", ["created_by"], unique=False
        )
        batch_op.create_foreign_key(
            f"fk_{table}_creator",
            "users",
            ["created_by"], ["id"],
            ondelete="SET NULL",
        )


def upgrade() -> None:
    # 1) 旧 created_by（用户名）先回填为 users.id，查不到 → NULL
    for table in ("agents", "prompts", "knowledge_bases", "tools"):
        _backfill_created_by(table)

    # 2) 4 张资源表 created_by 原地改造（VARCHAR→BIGINT，FK SET NULL + 索引）
    _recreate_with_bigint_created_by("agents")
    _recreate_with_bigint_created_by("prompts")
    _recreate_with_bigint_created_by("knowledge_bases")
    _recreate_with_bigint_created_by("tools")

    # 3) roles 新增 is_system
    with op.batch_alter_table("roles", recreate="always") as batch_op:
        batch_op.add_column(sa.Column(
            "is_system", sa.Boolean(),
            server_default=sa.text("0"), nullable=False,
            comment="内置角色标记（内置角色不可删除）",
        ))

    # 4) permissions 新增 module
    with op.batch_alter_table("permissions", recreate="always") as batch_op:
        batch_op.add_column(sa.Column(
            "module", sa.String(length=50),
            nullable=True, index=True,
            comment="模块分组（遗留种子码为 NULL）",
        ))

    # 5) models 新增 created_by（存量 NULL，公共资源；model_providers 不加）
    #    SQLite 不能 ALTER 加外键约束，models 用 batch 重建一次；
    #    索引在 batch 完成（表已换回原名）后再建
    with op.batch_alter_table("models", recreate="always") as batch_op:
        batch_op.add_column(sa.Column(
            "created_by", sa.BigInteger(),
            nullable=True,
            comment="创建者用户ID（NULL=公共资源）",
        ))
        batch_op.create_foreign_key(
            "fk_models_creator", "users", ["created_by"], ["id"],
            ondelete="SET NULL",
        )
    op.create_index("idx_models_created_by", "models", ["created_by"], unique=False)

    # 6) audit_logs 新表（追加写日志：仅 created_at，无 updated_at；
    #    外键随建表声明，SQLite 无法事后 ALTER 加约束）
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                  autoincrement=True, nullable=False),
        sa.Column("user_id", sa.BigInteger(),
                  sa.ForeignKey("users.id", ondelete="SET NULL", name="fk_audit_user"),
                  nullable=True,
                  comment="操作者用户ID（登录失败/未知用户时可空）"),
        sa.Column("username", sa.String(length=100), nullable=True,
                  comment="操作者用户名（冗余快照，用户删除后仍可追溯）"),
        sa.Column("action", sa.String(length=50), nullable=False,
                  comment="操作类型：login_success/login_fail/create/update/delete"),
        sa.Column("module", sa.String(length=50), nullable=False,
                  comment="模块：auth/user/role/permission/agent/model/prompt/knowledge/tool"),
        sa.Column("target_id", sa.BigInteger(), nullable=True,
                  comment="操作对象ID（资源ID，可空）"),
        sa.Column("detail", sa.Text(), nullable=True, comment="详情（JSON 文本）"),
        sa.Column("ip_address", sa.String(length=64), nullable=True, comment="来源IP"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(),
                  nullable=False, comment="发生时间"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_audit_user_id", "audit_logs", ["user_id"], unique=False)
    op.create_index("idx_audit_module", "audit_logs", ["module"], unique=False)
    op.create_index("idx_audit_action", "audit_logs", ["action"], unique=False)
    op.create_index("idx_audit_username", "audit_logs", ["username"], unique=False)
    op.create_index("idx_audit_created_at", "audit_logs", ["created_at"], unique=False)
    # fk_audit_user 已随建表声明，无需再 op.create_foreign_key（SQLite 不支持事后 ALTER 加约束）


def downgrade() -> None:
    # SQLite 无法 ALTER 删外键，audit_logs 直接删表（随表消失 fk_audit_user）
    for idx in ("idx_audit_user_id", "idx_audit_module", "idx_audit_action",
                "idx_audit_username", "idx_audit_created_at"):
        op.drop_index(idx, table_name="audit_logs")
    op.drop_table("audit_logs")

    # models：删外键 + 删列 + 删索引（batch）
    with op.batch_alter_table("models") as batch_op:
        batch_op.drop_constraint("fk_models_creator", type_='foreignkey')
    op.drop_index("idx_models_created_by", table_name="models")
    op.drop_column("models", "created_by")

    for table in ("agents", "prompts", "knowledge_bases", "tools"):
        with op.batch_alter_table(table) as batch_op:
            batch_op.drop_constraint(f"fk_{table}_creator", type_='foreignkey')
            batch_op.drop_index(f"idx_{table}_created_by")
            batch_op.alter_column(
                "created_by",
                type_=sa.String(length=100),
                existing_type=sa.BigInteger(),
                existing_nullable=True,
                comment="创建者",
            )

    with op.batch_alter_table("permissions") as batch_op:
        batch_op.drop_column("module")
    with op.batch_alter_table("roles") as batch_op:
        batch_op.drop_column("is_system")
