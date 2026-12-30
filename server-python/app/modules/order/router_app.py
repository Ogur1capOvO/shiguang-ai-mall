"""买家订单 / 个人中心接口（/api/app，需要登录）。"""

from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.core import idempotency, response
from app.core.deps import LoginAccount, require_login
from app.db.session import get_db
from app.modules.order import service
from app.modules.order.schemas import CreateOrderRequest

router = APIRouter(prefix="/api/app", tags=["买家订单"])


@router.post("/orders")
def create_order(
    request: CreateOrderRequest | None = None,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    """提交订单（支持 Idempotency-Key，重复提交回放首次结果）。"""
    data = idempotency.run(
        db,
        scope="order:create",
        account_id=login.id,
        key=idempotency_key,
        action=lambda: service.create(db, login.id, request or CreateOrderRequest()),
    )
    return response.ok(data, "下单成功")


@router.get("/orders")
def my_orders(
    status: str | None = None,
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    """我的订单（待付款 / 待发货 / 待收货 / 已完成 / 已取消）。"""
    return response.ok(service.mine(db, login.id, status))


@router.get("/orders/{order_no}")
def order_detail(
    order_no: str,
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    """订单详情。"""
    return response.ok(service.mine_detail(db, login.id, order_no))


@router.post("/orders/{order_no}/pay")
def pay_order(
    order_no: str,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    """付款（演示：直接标记为已付款）。"""
    data = idempotency.run(
        db,
        scope="order:pay",
        account_id=login.id,
        key=idempotency_key,
        action=lambda: service.pay(db, login.id, order_no),
    )
    return response.ok(data, "支付成功，等待商家发货")


@router.post("/orders/{order_no}/receive")
def receive_order(
    order_no: str,
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    """确认收货。"""
    return response.ok(service.receive(db, login.id, order_no), "已确认收货，交易完成")


@router.post("/orders/{order_no}/reorder")
def reorder(
    order_no: str,
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    """再来一单。"""
    count = service.reorder(db, login.id, order_no)
    message = f"已加入购物车 {count} 件商品" if count > 0 else "商品已下架，无法再来一单"
    return response.ok({"count": count}, message)


@router.post("/orders/{order_no}/cancel")
def cancel_order(
    order_no: str,
    login: LoginAccount = Depends(require_login),
    db: Session = Depends(get_db),
):
    """取消订单（库存退回）。"""
    return response.ok(service.cancel(db, login.id, order_no), "订单已取消")


@router.get("/profile")
def profile(login: LoginAccount = Depends(require_login), db: Session = Depends(get_db)):
    """个人中心聚合数据。"""
    return response.ok(service.profile(db, login.id))
