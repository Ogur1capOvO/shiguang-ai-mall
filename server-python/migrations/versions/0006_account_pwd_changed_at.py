"""账号改密时间：全新库由 0001 按模型建表，这里只给历史库补列。

Revision ID: 0006
Create Date: 2026-12-24
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """为 sys_account 增加 pwd_changed_at（已存在则跳过）。"""
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("sys_account")}
    if "pwd_changed_at" in columns:
        return
    op.add_column("sys_account", sa.Column("pwd_changed_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    """移除 pwd_changed_at。"""
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("sys_account")}
    if "pwd_changed_at" not in columns:
        return
    op.drop_column("sys_account", "pwd_changed_at")
