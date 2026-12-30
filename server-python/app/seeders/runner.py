"""种子执行入口：账号 → 商品 → 订单 → 会员（与原 Java 版 @Order 顺序一致）。"""

import logging

from sqlalchemy.orm import Session

from app.core.config import settings
from app.seeders import accounts, members, orders, products

logger = logging.getLogger("mall")


def run_all(db: Session) -> None:
    """按依赖顺序执行，各 Seeder 内部自行判空，可重复执行。"""
    if not settings.seed_enabled:
        logger.info("[seed] SEED_ENABLED=false，跳过演示数据种子")
        return
    accounts.seed(db)
    products.seed(db)
    orders.reseed(db)
    members.seed(db)
