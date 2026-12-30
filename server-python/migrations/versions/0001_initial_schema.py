"""初始库结构：按 ORM 模型建表（与 schema.sql 的 13 张表等价）。

Revision ID: 0001
Create Date: 2026-12-22
"""

from alembic import op

import app.db.models  # noqa: F401  注册全部模型
from app.db.base import Base

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """建表。"""
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    """删表。"""
    Base.metadata.drop_all(bind=op.get_bind())
