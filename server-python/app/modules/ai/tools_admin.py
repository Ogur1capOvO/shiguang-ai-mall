"""管理端工具：定位类只读；写操作一律只生成待确认草案，不直接改库。"""

from datetime import datetime, timedelta
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.db.models.account import Account
from app.db.models.order import Order
from app.modules.ai import actions
from app.modules.member import service as member_service
from app.modules.order import service as order_service
from app.modules.order import state
from app.modules.product import service_admin as product_service
from app.support.masking import mask_phone

MAX_LIMIT = 10
STATUSES = [name for name in state.STATUSES if name != "全部"]


def search_orders(
    db: Session,
    keyword: str | None = None,
    phone: str | None = None,
    status: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 8,
) -> dict[str, Any]:
    """后台订单定位（只读）：订单号/收件人模糊匹配，手机号精确匹配买家账号。"""
    order_service.close_expired(db)
    stmt = select(Order)
    if status and status.strip() and status.strip() != "全部":
        stmt = stmt.where(Order.status == status.strip())
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        stmt = stmt.where(or_(Order.order_no.like(kw), Order.receiver_name.like(kw)))
    if phone and phone.strip():
        # 只认买家账号手机号（精确），避免误命中收件人手机号带出他人订单
        stmt = stmt.where(
            Order.account_id.in_(select(Account.id).where(Account.phone == phone.strip()))
        )
    if date_from and date_from.strip():
        stmt = stmt.where(Order.created_at >= _day_start(date_from, "开始日期"))
    if date_to and date_to.strip():
        stmt = stmt.where(Order.created_at < _day_start(date_to, "结束日期") + timedelta(days=1))

    size = max(1, min(MAX_LIMIT, int(limit or 8)))
    orders = list(db.scalars(stmt.order_by(Order.id.desc()).limit(size)))
    return {"count": len(orders), "orders": [_order_brief(db, order) for order in orders]}


def search_products_admin(
    db: Session, keyword: str | None = None, status: str | None = None, limit: int = 8
) -> dict[str, Any]:
    """后台商品定位（只读）：关键词 + 在售/已下架/缺货/低库存。"""
    size = max(1, min(MAX_LIMIT, int(limit or 8)))
    payload = product_service.page(db, keyword, None, status, None, 1, size)
    return {
        "count": payload["total"],
        "products": [
            {
                "id": item["id"],
                "sku": item["sku"],
                "name": item["name"],
                "price": item["price"],
                "stock": item["stock"],
                "offShelf": item["offShelf"],
                "status": item["status"],
            }
            for item in payload["list"]
        ],
    }


def lookup_member(db: Session, keyword: str, limit: int = 5) -> dict[str, Any]:
    """按姓名 / 手机号 / 账号定位会员，附带最近订单（只读）。"""
    if not keyword or not keyword.strip():
        raise BizError("请提供会员姓名、手机号或账号")
    size = max(1, min(MAX_LIMIT, int(limit or 5)))
    payload = member_service.page(db, keyword, None, 1, size)
    members = []
    for row in payload["list"]:
        recent = list(
            db.scalars(
                select(Order)
                .where(Order.account_id == row["accountId"])
                .order_by(Order.id.desc())
                .limit(3)
            )
        )
        members.append(
            {
                "accountId": row["accountId"],
                "name": row["name"],
                "phone": mask_phone(row["phone"]),
                "level": row["level"],
                "status": row["status"],
                "orderCount": row["orderCount"],
                "spent": row["spent"],
                "recentOrders": [
                    {
                        "orderNo": order.order_no,
                        "status": order.status,
                        "amount": order.amount,
                        "createdAt": order.created_at,
                    }
                    for order in recent
                ],
            }
        )
    return {"count": len(members), "members": members}


def propose_ship_order(db: Session, account_id: int, order_no: str) -> dict[str, Any]:
    """生成发货草案（不执行）。"""
    order = order_service.by_no(db, (order_no or "").strip())
    if order["status"] != state.WAIT_SHIP:
        raise BizError(f"订单当前状态为「{order['status']}」，只有待发货订单可以发货")
    return _draft(
        db,
        account_id,
        "ship_order",
        {"order_no": order["orderNo"]},
        f"订单 {order['orderNo']} 发货",
    )


def propose_cancel_order(db: Session, account_id: int, order_no: str) -> dict[str, Any]:
    """生成取消订单草案（不执行）；取消会按现有逻辑回滚库存。"""
    order = order_service.by_no(db, (order_no or "").strip())
    if order["status"] not in (state.WAIT_PAY, state.WAIT_SHIP):
        raise BizError(f"订单当前状态为「{order['status']}」，不能取消")
    return _draft(
        db,
        account_id,
        "cancel_order",
        {"order_no": order["orderNo"]},
        f"取消订单 {order['orderNo']}（当前状态：{order['status']}）",
    )


def propose_update_product_status(
    db: Session, account_id: int, product_id: int, off_shelf: bool
) -> dict[str, Any]:
    """生成上下架草案（不执行）。"""
    product = product_service.require(db, int(product_id))
    action_text = "下架" if off_shelf else "上架"
    return _draft(
        db,
        account_id,
        "update_product_status",
        {"product_id": product.id, "off_shelf": bool(off_shelf)},
        f"商品「{product.name}」{action_text}",
    )


def propose_update_stock(
    db: Session, account_id: int, product_id: int, stock: int, sku_id: int | None = None
) -> dict[str, Any]:
    """生成改库存草案（不执行）；多规格商品必须指定 skuId。"""
    product = product_service.require(db, int(product_id))
    if int(stock) < 0:
        raise BizError("库存不能为负数")
    args: dict[str, Any] = {"product_id": product.id, "stock": int(stock)}
    if sku_id is not None:
        args["sku_id"] = int(sku_id)
    return _draft(
        db,
        account_id,
        "update_stock",
        args,
        f"商品「{product.name}」库存改为 {int(stock)}",
    )


def build(db: Session, account_id: int) -> list[BaseTool]:
    """管理端工具集：读工具直接执行，写工具只产出 token 草案。"""

    def tool_search_orders(
        keyword: str | None = None,
        phone: str | None = None,
        status: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        limit: int = 8,
    ) -> dict[str, Any]:
        return search_orders(db, keyword, phone, status, date_from, date_to, limit)

    def tool_search_products(
        keyword: str | None = None, status: str | None = None, limit: int = 8
    ) -> dict[str, Any]:
        return search_products_admin(db, keyword, status, limit)

    def tool_lookup_member(keyword: str, limit: int = 5) -> dict[str, Any]:
        return lookup_member(db, keyword, limit)

    def tool_propose_ship_order(order_no: str) -> dict[str, Any]:
        return propose_ship_order(db, account_id, order_no)

    def tool_propose_cancel_order(order_no: str) -> dict[str, Any]:
        return propose_cancel_order(db, account_id, order_no)

    def tool_propose_update_product_status(product_id: int, off_shelf: bool) -> dict[str, Any]:
        return propose_update_product_status(db, account_id, product_id, off_shelf)

    def tool_propose_update_stock(
        product_id: int, stock: int, sku_id: int | None = None
    ) -> dict[str, Any]:
        return propose_update_stock(db, account_id, product_id, stock, sku_id)

    return [
        StructuredTool.from_function(
            func=tool_search_orders,
            name="admin_search_orders",
            description=(
                "后台查询订单（只读）。keyword 模糊匹配订单号 / 收件人；"
                "phone 精确匹配买家账号手机号（不要填收件人手机号）；"
                "status 可选：待付款、待发货、已发货、已完成、已取消；"
                "date_from / date_to 为 YYYY-MM-DD。"
            ),
        ),
        StructuredTool.from_function(
            func=tool_search_products,
            name="admin_search_products",
            description=(
                "后台查询商品（只读）。keyword 匹配名称 / SKU / 品牌；"
                "status 可选：在售、已下架、缺货、低库存。返回商品 id 供写操作使用。"
            ),
        ),
        StructuredTool.from_function(
            func=tool_lookup_member,
            name="admin_lookup_member",
            description="按姓名 / 手机号 / 账号定位会员，返回等级、订单数与最近订单（只读）。",
        ),
        StructuredTool.from_function(
            func=tool_propose_ship_order,
            name="propose_ship_order",
            description="生成发货草案。不会立即发货，管理员需在后台确认 token 后才执行。",
        ),
        StructuredTool.from_function(
            func=tool_propose_cancel_order,
            name="propose_cancel_order",
            description="生成取消订单草案。不会立即取消，确认后才执行并回滚库存。",
        ),
        StructuredTool.from_function(
            func=tool_propose_update_product_status,
            name="propose_update_product_status",
            description="生成商品上下架草案。off_shelf=true 为下架，false 为上架，需确认后执行。",
        ),
        StructuredTool.from_function(
            func=tool_propose_update_stock,
            name="propose_update_stock",
            description="生成修改库存草案。多规格商品需传 sku_id，需确认后执行。",
        ),
    ]


def _order_brief(db: Session, order: Order) -> dict[str, Any]:
    """订单摘要：手机号脱敏，明细压成一行便于模型引用。"""
    vo = order_service.to_vo(db, order)
    return {
        "orderNo": vo["orderNo"],
        "status": vo["status"],
        "amount": vo["amount"],
        "buyerName": vo["buyerName"],
        "buyerPhone": mask_phone(vo["buyerPhone"]),
        "createdAt": vo["createdAt"],
        "items": [f"{item['name']} × {item['qty']}" for item in vo.get("items") or []],
    }


def _draft(
    db: Session, account_id: int, tool: str, args: dict[str, Any], summary: str
) -> dict[str, Any]:
    """统一草案返回：附带 token 与后续操作提示。"""
    draft = actions.create(db, account_id, tool, args, summary)
    draft["note"] = "已生成待确认草案，需管理员在后台确认后才会执行"
    return draft


def _day_start(text: str, label: str) -> datetime:
    """解析 YYYY-MM-DD，非法格式直接提示。"""
    try:
        return datetime.strptime(text.strip(), "%Y-%m-%d")
    except ValueError:
        raise BizError(f"{label}格式应为 YYYY-MM-DD") from None
