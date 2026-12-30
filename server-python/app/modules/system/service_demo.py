"""演示数据：查看数据量 / 重置订单、购物车、优惠券。"""

from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db.models.account import Account, LoginLog
from app.db.models.cart import CartItem
from app.db.models.catalog import Category, Product
from app.db.models.marketing import Coupon
from app.db.models.order import Order, OrderItem
from app.db.models.setting import Member
from app.seeders import orders as order_seeder


def status(db: Session) -> dict[str, Any]:
    """当前库内各表数据量。"""
    return {
        "accounts": _count(db, Account),
        "members": _count(db, Member),
        "categories": _count(db, Category),
        "products": _count(db, Product),
        "orders": _count(db, Order),
        "coupons": _count(db, Coupon),
        "cartItems": _count(db, CartItem),
        "datasource": "MySQL",
    }


def reset(db: Session) -> dict[str, Any]:
    """重置演示数据：清空订单 / 购物车 / 优惠券 / 登录日志后重新种入。"""
    db.execute(delete(OrderItem))
    db.execute(delete(Order))
    db.execute(delete(CartItem))
    db.execute(delete(Coupon))
    db.execute(delete(LoginLog))
    db.commit()
    order_seeder.reseed(db)
    return {
        "orders": _count(db, Order),
        "orderItems": _count(db, OrderItem),
        "coupons": _count(db, Coupon),
        "carts": 0,
    }


def _count(db: Session, model: Any) -> int:
    return int(db.scalar(select(func.count()).select_from(model)) or 0)
