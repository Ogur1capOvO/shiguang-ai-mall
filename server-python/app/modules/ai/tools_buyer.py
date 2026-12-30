"""买家端工具：全部只读，账号由服务端注入，模型无法指定他人身份。"""

from decimal import Decimal, InvalidOperation
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.db.models.catalog import Product
from app.modules.order import service as order_service
from app.modules.product import assembler

MAX_LIMIT = 10


def search_products(
    db: Session,
    keyword: str | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    limit: int = 5,
) -> dict[str, Any]:
    """在售商品检索（只读）：关键词 + 价格区间。"""
    stmt = select(Product).where(Product.off_shelf.is_(False), Product.stock > 0)
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        stmt = stmt.where(
            or_(Product.name.like(kw), Product.subtitle.like(kw), Product.brand.like(kw))
        )
    if min_price is not None:
        stmt = stmt.where(Product.price >= _decimal(min_price, "最低价"))
    if max_price is not None:
        stmt = stmt.where(Product.price <= _decimal(max_price, "最高价"))

    size = max(1, min(MAX_LIMIT, int(limit or 5)))
    rows = list(db.scalars(stmt.order_by(Product.sales.desc()).limit(size)))
    cards = assembler.cards_of(db, rows)
    return {
        "count": len(cards),
        "products": [
            {
                "id": card["id"],
                "name": card["name"],
                "price": card["price"],
                "stock": card["stock"],
                "tags": card["tags"],
            }
            for card in cards
        ],
    }


def list_my_orders(
    db: Session, account_id: int, status: str | None = None, limit: int = 5
) -> dict[str, Any]:
    """当前用户的订单列表（只读）。"""
    orders = order_service.mine(db, account_id, status)[: max(1, min(MAX_LIMIT, int(limit or 5)))]
    return {
        "count": len(orders),
        "orders": [
            {
                "orderNo": order["orderNo"],
                "status": order["status"],
                "amount": order["amount"],
                "createdAt": order["createdAt"],
                "items": [f"{item['name']} × {item['qty']}" for item in order.get("items") or []],
            }
            for order in orders
        ],
    }


def get_my_order(db: Session, account_id: int, order_no: str) -> dict[str, Any]:
    """当前用户按订单号查详情（只读），他人订单按不存在处理。"""
    return order_service.mine_detail(db, account_id, (order_no or "").strip())


def build(db: Session, account_id: int) -> list[BaseTool]:
    """绑定当前会话与账号的工具集：账号不暴露给模型。"""

    def tool_search_products(
        keyword: str | None = None,
        min_price: float | None = None,
        max_price: float | None = None,
        limit: int = 5,
    ) -> dict[str, Any]:
        return search_products(db, keyword, min_price, max_price, limit)

    def tool_list_my_orders(status: str | None = None, limit: int = 5) -> dict[str, Any]:
        return list_my_orders(db, account_id, status, limit)

    def tool_get_my_order(order_no: str) -> dict[str, Any]:
        return get_my_order(db, account_id, order_no)

    return [
        StructuredTool.from_function(
            func=tool_search_products,
            name="search_products",
            description=(
                "查询在售商品（只读）。keyword 匹配商品名、副标题、品牌；"
                "min_price / max_price 为价格区间（元）；limit 最多 10 条。"
            ),
        ),
        StructuredTool.from_function(
            func=tool_list_my_orders,
            name="list_my_orders",
            description=(
                "查询当前登录用户自己的订单列表（只读）。"
                "status 可选：待付款、待发货、待收货、已完成、已取消；不传为全部。"
            ),
        ),
        StructuredTool.from_function(
            func=tool_get_my_order,
            name="get_my_order",
            description="按订单号查询当前登录用户自己的订单详情（只读）。",
        ),
    ]


def _decimal(value: float, label: str) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise BizError(f"{label}不合法") from None
