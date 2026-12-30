"""仪表盘聚合：KPI、14 天趋势、分类占比、待处理订单、热销 Top5。"""

from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.account import Account
from app.db.models.catalog import Category, Product
from app.db.models.order import Order, OrderItem
from app.modules.order import service as order_service
from app.modules.product import assembler
from app.support.money import ZERO

PALETTE = ["#FF5A2D", "#7A5AF8", "#1FA25A", "#E0A830", "#2E6BD8", "#D6453D"]


def _kpi(label: str, value: Any, unit: str, icon: str, tone: str, trend: str) -> dict[str, Any]:
    return {
        "label": label,
        "value": value,
        "unit": unit,
        "icon": icon,
        "tone": tone,
        "trend": trend,
    }


def dashboard(db: Session) -> dict[str, Any]:
    """后台首页数据，一次性返回，避免前端多次请求。"""
    order_service.close_expired(db)
    today = date.today()
    start_of_today = datetime.combine(today, datetime.min.time())
    start14 = datetime.combine(today - timedelta(days=13), datetime.min.time())

    orders = list(
        db.scalars(select(Order).where(Order.status != "已取消").order_by(Order.id.desc()))
    )
    today_orders = [o for o in orders if o.created_at and o.created_at >= start_of_today]
    today_amount = sum((o.amount or ZERO for o in today_orders), ZERO)
    new_users = int(
        db.scalar(
            select(func.count())
            .select_from(Account)
            .where(Account.role == "user", Account.created_at >= start_of_today)
        )
        or 0
    )
    pending_ship = int(
        db.scalar(select(func.count()).select_from(Order).where(Order.status == "待发货")) or 0
    )

    return {
        "kpis": [
            _kpi("今日销售额", today_amount, "¥", "¥", "o", "实时统计"),
            _kpi("今日订单", len(today_orders), "", "✓", "g", "实时统计"),
            _kpi("新增用户", new_users, "", "+", "b", "今日注册"),
            _kpi("待发货订单", pending_ship, "", "◷", "a", "需尽快处理"),
        ],
        "trend": _trend(db, start14),
        "categoryShare": _category_share(db, start14),
        "weekAmount": sum(
            (
                o.amount or ZERO
                for o in orders
                if o.created_at
                and o.created_at >= datetime.combine(today - timedelta(days=6), datetime.min.time())
            ),
            ZERO,
        ),
        "pending": _pending(db),
        "top": _top(db),
    }


def login_summary(db: Session) -> dict[str, Any]:
    """登录页左侧经营数据卡。"""
    start_of_today = datetime.combine(date.today(), datetime.min.time())
    orders = list(db.scalars(select(Order).where(Order.status != "已取消")))
    today_amount = sum(
        (o.amount or ZERO for o in orders if o.created_at and o.created_at >= start_of_today),
        ZERO,
    )
    done = sum(1 for o in orders if o.status in ("已完成", "已发货"))
    rate = 0
    if orders:
        rate = int(
            (Decimal(done) * 100 / Decimal(len(orders))).quantize(
                Decimal("1"), rounding=ROUND_HALF_UP
            )
        )
    return {"todayAmount": today_amount, "orderRate": rate}


def _trend(db: Session, since: datetime) -> list[dict[str, Any]]:
    """近 14 天每天的成交额与订单数，空日期补 0。"""
    rows = db.scalars(select(Order).where(Order.status != "已取消", Order.created_at >= since))
    by_day: dict[str, list[Any]] = {}
    for order in rows:
        if order.created_at is None:
            continue
        key = order.created_at.strftime("%m/%d")
        acc = by_day.setdefault(key, [ZERO, 0])
        acc[0] += order.amount or ZERO
        acc[1] += 1
    start = since.date()
    return [
        {
            "date": (start + timedelta(days=i)).strftime("%m/%d"),
            "amount": by_day.get((start + timedelta(days=i)).strftime("%m/%d"), [0, 0])[0],
            "orders": by_day.get((start + timedelta(days=i)).strftime("%m/%d"), [0, 0])[1],
        }
        for i in range(14)
    ]


def _category_share(db: Session, since: datetime) -> list[dict[str, Any]]:
    """近 14 天各分类成交额占比。"""
    order_ids = list(
        db.scalars(select(Order.id).where(Order.status != "已取消", Order.created_at >= since))
    )
    if not order_ids:
        return []
    names = {c.id: c.name for c in db.scalars(select(Category))}
    products = {p.id: p for p in db.scalars(select(Product))}
    by_category: dict[str, Decimal] = {}
    for item in db.scalars(select(OrderItem).where(OrderItem.order_id.in_(order_ids))):
        product = products.get(item.product_id)
        if product is None:
            continue
        name = names.get(product.category_id, "其它")
        amount = (item.price or ZERO) * (item.qty or 0)
        by_category[name] = by_category.get(name, ZERO) + amount

    total = sum(by_category.values(), ZERO)
    result = []
    for index, (name, amount) in enumerate(by_category.items()):
        percent = 0
        if total != 0:
            percent = int((amount * 100 / total).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        result.append({"name": name, "percent": percent, "color": PALETTE[index % len(PALETTE)]})
    return result


def _pending(db: Session) -> list[dict[str, Any]]:
    """待处理订单（待付款 / 待发货）Top3。"""
    orders = list(
        db.scalars(
            select(Order)
            .where(Order.status.in_(["待付款", "待发货"]))
            .order_by(Order.id.desc())
            .limit(3)
        )
    )
    result = []
    for order in orders:
        items = list(db.scalars(select(OrderItem).where(OrderItem.order_id == order.id).limit(1)))
        first = items[0] if items else None
        result.append(
            {
                "orderNo": order.order_no,
                "name": first.name if first else "订单商品",
                "thumb": first.cover if first else None,
                "status": order.status,
                "amount": order.amount,
            }
        )
    return result


def _top(db: Session) -> list[dict[str, Any]]:
    """热销 Top5。"""
    products = list(db.scalars(select(Product).order_by(Product.sales.desc()).limit(5)))
    covers = assembler.cover_map(db, [p.id for p in products])
    return [
        {
            "id": p.id,
            "name": p.name,
            "cover": covers.get(p.id),
            "sales": p.sales,
            "amount": (p.price or ZERO) * (p.sales or 0),
            "stock": p.stock,
            "offShelf": bool(p.off_shelf),
        }
        for p in products
    ]
