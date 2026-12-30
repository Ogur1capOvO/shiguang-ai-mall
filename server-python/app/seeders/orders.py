"""演示订单 / 优惠券种子：订单时间按「今天往前推 N 天」生成，仪表盘才有真实趋势。"""

import logging
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.account import Account
from app.db.models.catalog import Product, Sku
from app.db.models.marketing import Coupon
from app.db.models.order import Order, OrderItem
from app.modules.product import assembler

logger = logging.getLogger("mall")

# 单号, SKU, 数量, 收件人, 状态, 几天前, 下单时间, 所属账号
ORDERS = [
    ("#SG202610150012", "DG-2026-001", 1, "陈**", "待发货", 0, "09:12", "13800004210"),
    ("#SG202610150018", "SP-2026-015", 2, "王**", "待发货", 0, "09:05", "13800004210"),
    ("#SG202610150021", "FS-2026-018", 1, "李**", "待付款", 1, "08:47", "13800004210"),
    ("#SG202610150006", "DG-2026-002", 1, "赵**", "已发货", 2, "21:33", "13612347754"),
    ("#SG202610140092", "FS-2026-021", 1, "孙**", "已完成", 3, "18:02", "13512342280"),
    ("#SG202610140076", "JJ-2026-007", 1, "周**", "已完成", 4, "16:40", "13412341907"),
    ("#SG202610140041", "DG-2026-009", 1, "吴**", "已取消", 5, "12:19", "13312345541"),
    ("#SG202610130128", "JJ-2026-011", 2, "郑**", "已完成", 6, "20:55", "13212348816"),
]

COUPONS = [
    ("满 300 减 50", 300, 50, "进行中", 1280, 642),
    ("满 500 减 100", 500, 100, "进行中", 860, 318),
    ("满 1000 减 250", 1000, 250, "进行中", 420, 96),
    ("新人立减 20", 0, 20, "已停用", 2400, 1520),
]


def reseed(db: Session) -> None:
    """重置演示订单与优惠券（供演示数据重置接口调用）。"""
    seed_coupons(db)
    seed_orders(db)


def seed_coupons(db: Session) -> None:
    if int(db.scalar(select(func.count()).select_from(Coupon)) or 0) > 0:
        return
    today = date.today()
    for label, threshold, minus, status, claimed, used in COUPONS:
        db.add(
            Coupon(
                label=label,
                threshold=Decimal(threshold),
                minus=Decimal(minus),
                status=status,
                start_at=today - timedelta(days=20),
                end_at=today + timedelta(days=20),
                claimed=claimed,
                used=used,
            )
        )
    db.commit()
    logger.info("[seed] 已种入 %s 张优惠券", len(COUPONS))


def seed_orders(db: Session) -> None:
    existing = int(db.scalar(select(func.count()).select_from(Order)) or 0)
    if existing > 0:
        logger.info("[seed] 订单表已有 %s 条数据，跳过种子", existing)
        return

    fallback = db.scalar(
        select(Account).where(Account.role == "user").order_by(Account.id.asc()).limit(1)
    )
    if fallback is None:
        logger.warning("[seed] 没有买家账号，跳过订单种子")
        return

    today = date.today()
    for order_no, sku_code, qty, receiver, status, days_ago, clock, phone in ORDERS:
        product = db.scalar(select(Product).where(Product.sku == sku_code).limit(1))
        if product is None:
            continue
        first_sku = db.scalar(
            select(Sku).where(Sku.product_id == product.id).order_by(Sku.id.asc()).limit(1)
        )
        price = first_sku.price if first_sku else product.price
        owner = db.scalar(select(Account).where(Account.account == phone).limit(1)) or fallback

        created_at = datetime.combine(
            today - timedelta(days=days_ago), datetime.min.time()
        ).replace(hour=int(clock[:2]), minute=int(clock[3:]))
        if status == "待付款":
            # 待付款订单固定落在下单超时窗口内，避免演示数据被自动关单
            created_at = datetime.now() - timedelta(minutes=5)
        items_amount = price * qty
        order = Order(
            order_no=order_no,
            account_id=owner.id,
            status=status,
            items_amount=items_amount,
            discount=Decimal("0.00"),
            amount=items_amount,
            receiver_name=receiver,
            receiver_phone=owner.phone,
            address="陕西省西安市 雁塔区",
            created_at=created_at,
        )
        db.add(order)
        db.flush()
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=product.id,
                sku_id=first_sku.id if first_sku else None,
                name=product.name,
                spec=(
                    assembler.format_spec(db, product.id, first_sku.spec_key)
                    if first_sku
                    else "默认规格"
                ),
                cover=assembler.cover(db, product.id),
                price=price,
                market_price=product.market_price,
                qty=qty,
            )
        )
    db.commit()
    logger.info("[seed] 已种入 %s 条演示订单", len(ORDERS))
