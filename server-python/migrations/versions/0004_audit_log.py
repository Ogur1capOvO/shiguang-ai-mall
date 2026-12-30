"""审计表：全新库由 0001 按模型建表，这里只给历史库补建。

Revision ID: 0004
Create Date: 2026-12-22
"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """创建 sys_audit_log（已存在则跳过）。"""
    inspector = sa.inspect(op.get_bind())
    if "sys_audit_log" in inspector.get_table_names():
        return
    op.create_table(
        "sys_audit_log",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=False),
        sa.Column("account_id", sa.BigInteger(), nullable=True),
        sa.Column("method", sa.String(length=8), nullable=False),
        sa.Column("path", sa.String(length=255), nullable=False),
        sa.Column("status", sa.Integer(), nullable=False),
        sa.Column("ip", sa.String(length=64), nullable=False),
        sa.Column("cost_ms", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_audit_created", "sys_audit_log", ["created_at"])


def downgrade() -> None:
    """删除 sys_audit_log。"""
    op.drop_index("idx_audit_created", table_name="sys_audit_log")
    op.drop_table("sys_audit_log")
