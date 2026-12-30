"""幂等表：全新库由 0001 按模型建表，这里只给历史库补建。

Revision ID: 0002
Create Date: 2026-12-22
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """创建 sp_idempotency（已存在则跳过）。"""
    inspector = sa.inspect(op.get_bind())
    if "sp_idempotency" in inspector.get_table_names():
        return
    op.create_table(
        "sp_idempotency",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("scope", sa.String(length=32), nullable=False),
        sa.Column("key", sa.String(length=64), nullable=False),
        sa.Column("account_id", sa.BigInteger(), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("scope", "key", name="uk_idempotency_scope_key"),
    )


def downgrade() -> None:
    """删除 sp_idempotency。"""
    op.drop_table("sp_idempotency")
