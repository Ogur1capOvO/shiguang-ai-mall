"""查询索引：订单列表、商品筛选、登录风控。

全新库由 0001 按模型建表（模型已声明同名索引），这里只给历史库补建。

Revision ID: 0003
Create Date: 2026-12-22
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

INDEXES = (
    ("sp_order", "idx_order_account_status", ["account_id", "status", "created_at"]),
    ("sp_product", "idx_product_category", ["category_id", "off_shelf", "stock"]),
    ("sys_login_log", "idx_login_log_account", ["account", "created_at"]),
)


def upgrade() -> None:
    """按需补建索引（已存在则跳过）。"""
    inspector = sa.inspect(op.get_bind())
    for table, name, columns in INDEXES:
        existing = {index["name"] for index in inspector.get_indexes(table)}
        if name in existing:
            continue
        op.create_index(name, table, columns)


def downgrade() -> None:
    """删除本次新增索引。"""
    for table, name, _ in INDEXES:
        op.drop_index(name, table_name=table)
