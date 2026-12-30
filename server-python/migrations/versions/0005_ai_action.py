"""AI 待确认动作表：全新库由 0001 按模型建表，这里只给历史库补建。

Revision ID: 0005
Create Date: 2026-12-23
"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """创建 sys_ai_action（已存在则跳过）。"""
    inspector = sa.inspect(op.get_bind())
    if "sys_ai_action" in inspector.get_table_names():
        return
    op.create_table(
        "sys_ai_action",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("token", sa.String(length=64), nullable=False),
        sa.Column("account_id", sa.BigInteger(), nullable=False),
        sa.Column("tool", sa.String(length=64), nullable=False),
        sa.Column("args_json", sa.JSON(), nullable=False),
        sa.Column("summary", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("executed_at", sa.DateTime(), nullable=True),
        sa.Column("result_json", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token"),
    )
    op.create_index(
        "idx_ai_action_account", "sys_ai_action", ["account_id", "status", "created_at"]
    )


def downgrade() -> None:
    """删除 sys_ai_action。"""
    op.drop_index("idx_ai_action_account", table_name="sys_ai_action")
    op.drop_table("sys_ai_action")
