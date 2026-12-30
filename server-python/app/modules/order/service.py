"""订单业务逻辑：下单扣库存、支付、发货、收货、取消回滚、再来一单。"""

import random
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.core import eventbus
from app.core.config import settings
from app.core.errors import BizError
from app.core.pagination import clamp_page
from app.db.models.account import Account
from app.db.models.cart import CartItem
from app.db.models.catalog import Product, Sku
from app.db.models.order import Order, OrderItem
from app.modules.cart import service as cart_service
from app.modules.cart.schemas import CartAddRequest
from app.modules.coupon import service as coupon_service
from app.modules.order import inventory, state
from app.modules.order.schemas import CreateOrderRequest
from app.modules.product import assembler
from app.support.money import ZERO

STATUSES = state.STATUSES
DEFAULT_ADDRESS = "陕西省西安市 雁塔区"


def create(db: Session, account_id: int, request: CreateOrderRequest) -> dict[str, Any]:
    """下单：校验勾选行 → 计算金额与优惠 → 扣库存、加销量 → 清空购物车。"""
    rows = list(
        db.scalars(
            select(CartItem).where(CartItem.account_id == account_id, CartItem.checked.is_(True))
        )
    )
    if not rows:
        raise BizError("请先勾选要结算的商品")

    items_amount = ZERO
    pending: list[OrderItem] = []
    for row in rows:
        product = db.get(Product, row.product_id)
        sku = db.get(Sku, row.sku_id)
        if product is None or product.off_shelf:
            name = "商品" if product is None else product.name
            raise BizError(f"「{name}」已下架，请先移出购物车")
        if sku is None or not sku.enabled:
            raise BizError(f"「{product.name}」所选规格已失效")
        qty = row.qty or 1
        if not sku.stock or sku.stock < qty:
            raise BizError(f"「{product.name}」库存不足，当前仅剩 {sku.stock or 0} 件")

        pending.append(
            OrderItem(
                product_id=product.id,
                sku_id=sku.id,
                name=product.name,
                spec=assembler.format_spec(db, product.id, sku.spec_key),
                cover=assembler.cover(db, product.id),
                price=sku.price,
                market_price=product.market_price,
                qty=qty,
            )
        )
        items_amount += sku.price * qty

    coupon = coupon_service.best_for(db, items_amount, request.coupon_id)
    discount = Decimal(coupon["minus"]) if coupon else ZERO
    if discount > items_amount:
        discount = items_amount
    amount = max(ZERO, items_amount - discount)

    buyer = db.get(Account, account_id)
    order = Order(
        order_no=f"#SG{datetime.now():%Y%m%d%H%M%S}{random.randint(0, 999):03d}",
        account_id=account_id,
        status=state.WAIT_PAY,
        items_amount=items_amount,
        discount=discount,
        amount=amount,
        coupon_id=coupon["id"] if coupon else None,
        receiver_name=_first_text(request.receiver_name, buyer.name if buyer else ""),
        receiver_phone=_first_text(request.receiver_phone, buyer.phone if buyer else ""),
        address=_first_text(request.address, DEFAULT_ADDRESS),
        remark=request.remark,
    )
    db.add(order)
    db.flush()

    # 固定加锁顺序（商品 → SKU 已由条件更新保证，这里按商品 ID 排序）降低并发死锁概率
    for item in sorted(pending, key=lambda it: (it.product_id, it.sku_id or 0)):
        item.order_id = order.id
        db.add(item)
        inventory.deduct(
            db,
            product_id=item.product_id,
            sku_id=item.sku_id,
            qty=item.qty or 1,
            name=item.name,
        )
    db.flush()

    if coupon:
        coupon_service.mark_used(db, coupon["id"])
    for row in rows:
        db.delete(row)
    db.commit()
    vo = to_vo(db, order)
    # 事务提交后再发事件，避免回滚了还通知下游；失败只告警不影响下单结果
    eventbus.publish(
        "order.created",
        {"orderNo": order.order_no, "accountId": account_id, "amount": float(amount)},
        key=order.order_no,
    )
    return vo


def mine(db: Session, account_id: int, status: str | None) -> list[dict[str, Any]]:
    """我的订单；买家端的「待收货」映射为「已发货」。"""
    close_expired(db)
    query = select(Order).where(Order.account_id == account_id).order_by(Order.id.desc())
    if status and status.strip() and status != "全部":
        query = query.where(Order.status == (state.SHIPPED if status == "待收货" else status))
    return _with_items(db, list(db.scalars(query)))


def mine_detail(db: Session, account_id: int, order_no: str) -> dict[str, Any]:
    """买家查看自己的订单详情。"""
    close_expired(db)
    return to_vo(db, _require_own(db, account_id, order_no))


def pay(db: Session, account_id: int, order_no: str) -> dict[str, Any]:
    """付款：待付款 → 待发货。"""
    close_expired(db)
    order = _require_own(db, account_id, order_no)
    _advance(db, order, "pay", paid_at=datetime.now())
    db.commit()
    vo = to_vo(db, order)
    eventbus.publish(
        "order.paid",
        {"orderNo": order.order_no, "accountId": account_id, "amount": float(order.amount)},
        key=order.order_no,
    )
    return vo


def receive(db: Session, account_id: int, order_no: str) -> dict[str, Any]:
    """确认收货：已发货 → 已完成。"""
    order = _require_own(db, account_id, order_no)
    _advance(db, order, "receive", finished_at=datetime.now())
    db.commit()
    return to_vo(db, order)


def cancel(db: Session, account_id: int, order_no: str) -> dict[str, Any]:
    """取消订单：未发货场景退回库存并回滚销量。"""
    order = _require_own(db, account_id, order_no)
    _advance(db, order, "cancel", canceled_at=datetime.now())
    _restore_stock(db, _items_of(db, order.id))
    db.commit()
    vo = to_vo(db, order)
    eventbus.publish(
        "order.closed",
        {"orderNo": order.order_no, "accountId": account_id, "reason": "buyer_cancel"},
        key=order.order_no,
    )
    return vo


def reorder(db: Session, account_id: int, order_no: str) -> int:
    """再来一单：把订单商品重新加入购物车，失效商品跳过。"""
    order = _require_own(db, account_id, order_no)
    count = 0
    for item in _items_of(db, order.id):
        request = CartAddRequest(product_id=item.product_id, sku_id=item.sku_id, qty=item.qty or 1)
        try:
            cart_service.add(db, account_id, request)
            count += 1
        except BizError:
            continue
    return count


def profile(db: Session, account_id: int) -> dict[str, Any]:
    """个人中心：账号信息 + 订单状态计数 + 最近 3 单。"""
    close_expired(db)
    account = db.get(Account, account_id)
    if account is None:
        raise BizError("登录状态已失效，请重新登录", 401)
    orders = list(db.scalars(select(Order).where(Order.account_id == account_id)))

    counts = {
        "waitPay": _count_by(orders, state.WAIT_PAY),
        "waitShip": _count_by(orders, state.WAIT_SHIP),
        "waitReceive": _count_by(orders, state.SHIPPED),
        "waitComment": 0,
        "aftersale": 0,
        "coupon": len(coupon_service.list_active(db)),
        "collect": 0,
        "footprint": 0,
        "points": 0,
        "address": 0,
    }
    recent = [o for o in orders if o.status != state.CANCELED][:3]
    return {
        "user": {
            "id": account.id,
            "name": account.name,
            "account": account.account,
            "avatar": (account.name or "买")[:1],
            "level": "普通会员",
            "growth": 0,
        },
        "counts": counts,
        "orders": _with_items(db, recent),
    }


def admin_page(
    db: Session, status: str | None, keyword: str | None, page_no: int, size: int
) -> dict[str, Any]:
    """后台订单分页：附带状态枚举与各状态数量。"""
    close_expired(db)
    page_no, size = clamp_page(page_no, size)
    query = select(Order)
    if status and status.strip() and status != "全部":
        query = query.where(Order.status == status)
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        query = query.where(
            or_(
                Order.order_no.like(kw),
                Order.receiver_name.like(kw),
                Order.receiver_phone.like(kw),
            )
        )
    query = query.order_by(Order.id.desc())

    total = int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)
    orders = list(db.scalars(query.limit(size).offset((page_no - 1) * size)))
    return {
        "list": _with_items(db, orders),
        "total": total,
        "page": page_no,
        "size": size,
        "pages": max(1, (total + size - 1) // size),
        "statuses": STATUSES,
        "counts": {name: _count_status(db, name) for name in STATUSES},
    }


def by_no(db: Session, order_no: str) -> dict[str, Any]:
    """后台订单详情。"""
    close_expired(db)
    return to_vo(db, _require_order(db, order_no))


def ship(db: Session, order_no: str) -> dict[str, Any]:
    """发货：待发货 → 已发货。"""
    order = _require_order(db, order_no)
    _advance(db, order, "ship", shipped_at=datetime.now())
    db.commit()
    return to_vo(db, order)


def urge(db: Session, order_no: str) -> dict[str, Any]:
    """催付（演示：不改状态）。"""
    return to_vo(db, _require_order(db, order_no))


def delete_order(db: Session, order_no: str) -> None:
    """删除订单；未发货 / 未完成的先把库存还回去。"""
    order = _require_order(db, order_no)
    items = _items_of(db, order.id)
    if order.status not in (state.SHIPPED, state.FINISHED):
        _restore_stock(db, items)
    db.execute(delete(OrderItem).where(OrderItem.order_id == order.id))
    db.execute(delete(Order).where(Order.id == order.id))
    db.commit()


def close_expired(db: Session) -> int:
    """关闭超时未支付订单并退回库存，返回关闭数量。

    读路径上的兜底：后续接入调度任务后由任务统一调用，这里保证列表 / 详情
    看到的待付款订单不会长期占着库存。
    """
    minutes = settings.order_pay_timeout_minutes
    if minutes <= 0:
        return 0
    deadline = datetime.now() - timedelta(minutes=minutes)
    expired = list(
        db.scalars(select(Order).where(Order.status == state.WAIT_PAY, Order.created_at < deadline))
    )
    for order in expired:
        _restore_stock(db, _items_of(db, order.id))
        order.status = state.CANCELED
        order.canceled_at = datetime.now()
    if expired:
        db.commit()
        for order in expired:
            eventbus.publish(
                "order.closed",
                {"orderNo": order.order_no, "accountId": order.account_id, "reason": "pay_timeout"},
                key=order.order_no,
            )
    return len(expired)


def to_vo(db: Session, order: Order) -> dict[str, Any]:
    """订单出参（买家端与管理端共用）。"""
    vo = _base_vo(order)
    vo["items"] = [_item_vo(item) for item in _items_of(db, order.id)]
    return vo


def _base_vo(order: Order) -> dict[str, Any]:
    return {
        "id": order.id,
        "orderNo": order.order_no,
        "status": order.status,
        "itemsAmount": order.items_amount,
        "discount": order.discount,
        "amount": order.amount,
        "buyerName": order.receiver_name,
        "buyerPhone": order.receiver_phone,
        "address": order.address,
        "remark": order.remark,
        "createdAt": order.created_at,
        "paidAt": order.paid_at,
        "shippedAt": order.shipped_at,
        "finishedAt": order.finished_at,
        "canceledAt": order.canceled_at,
        "items": [],
    }


def _item_vo(item: OrderItem) -> dict[str, Any]:
    return {
        "productId": item.product_id,
        "skuId": item.sku_id,
        "name": item.name,
        "spec": item.spec,
        "cover": item.cover,
        "price": item.price,
        "marketPrice": item.market_price,
        "qty": item.qty,
    }


def _with_items(db: Session, orders: list[Order]) -> list[dict[str, Any]]:
    """一次查出所有明细，避免 N+1。"""
    if not orders:
        return []
    rows = list(db.scalars(select(OrderItem).where(OrderItem.order_id.in_([o.id for o in orders]))))
    grouped: dict[int, list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(row.order_id, []).append(_item_vo(row))
    result = []
    for order in orders:
        vo = _base_vo(order)
        vo["items"] = grouped.get(order.id, [])
        result.append(vo)
    return result


def _items_of(db: Session, order_id: int) -> list[OrderItem]:
    return list(db.scalars(select(OrderItem).where(OrderItem.order_id == order_id)))


def _advance(db: Session, order: Order, action: str, **values: Any) -> None:
    """按状态机推进订单；条件更新兜住并发，避免同一订单被重复回滚库存。"""
    target = state.transit(order, action)
    changed = db.execute(
        update(Order)
        .where(Order.id == order.id, Order.status.in_(state.sources(action, target)))
        .values(status=target, **values),
        execution_options={"synchronize_session": False},
    ).rowcount
    if not changed:
        raise BizError(state.message_of(action))
    db.expire(order)


def _restore_stock(db: Session, items: list[OrderItem]) -> None:
    """库存退回 + 销量回滚。"""
    for item in items:
        inventory.restore(db, product_id=item.product_id, sku_id=item.sku_id, qty=item.qty or 0)


def _require_own(db: Session, account_id: int, order_no: str) -> Order:
    """只能操作自己的订单，越权按「订单不存在」处理。"""
    order = db.scalar(
        select(Order).where(Order.order_no == order_no, Order.account_id == account_id).limit(1)
    )
    if order is None:
        raise BizError("订单不存在", 404)
    return order


def _require_order(db: Session, order_no: str) -> Order:
    order = db.scalar(select(Order).where(Order.order_no == order_no).limit(1))
    if order is None:
        raise BizError("订单不存在", 404)
    return order


def _count_by(orders: list[Order], status: str) -> int:
    return sum(1 for order in orders if order.status == status)


def _count_status(db: Session, status: str) -> int:
    stmt = select(func.count()).select_from(Order)
    if status != "全部":
        stmt = stmt.where(Order.status == status)
    return int(db.scalar(stmt) or 0)


def _first_text(value: str | None, fallback: str | None) -> str:
    return value if value and value.strip() else (fallback or "")
