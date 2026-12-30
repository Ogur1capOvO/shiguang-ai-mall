"""管理端 AI 写操作：先生成草案，管理员确认后才执行，单次有效。"""

import logging
import secrets
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import BizError
from app.db.models.ai import CANCELLED, CONFIRMED, EXPIRED, FAILED, PENDING, AiAction
from app.db.models.catalog import Sku
from app.db.models.order import Order
from app.modules.order import service as order_service
from app.modules.product import service_admin as product_service

logger = logging.getLogger("mall.ai")

MIN_TTL_SECONDS = 30


def create(
    db: Session,
    account_id: int,
    tool: str,
    args: dict[str, Any],
    summary: str,
) -> dict[str, Any]:
    """登记待确认草案；只落库，不触碰业务数据。"""
    if tool not in _EXECUTORS:
        raise BizError("不支持的写操作", 400)
    now = datetime.now()
    action = AiAction(
        token=secrets.token_urlsafe(24),
        account_id=account_id,
        tool=tool,
        args_json=dict(args),
        summary=summary[:255],
        status=PENDING,
        created_at=now,
        expires_at=now + timedelta(seconds=max(MIN_TTL_SECONDS, settings.ai_action_ttl_seconds)),
    )
    db.add(action)
    db.commit()
    return to_vo(action)


def confirm(db: Session, token: str, account_id: int, approve: bool) -> dict[str, Any]:
    """确认或取消草案；只有发起人可操作，且只执行一次。"""
    action = db.scalar(select(AiAction).where(AiAction.token == token).limit(1))
    if action is None:
        raise BizError("操作不存在或已失效", 404)
    if action.account_id != account_id:
        raise BizError("只能处理自己发起的操作", 403)
    if action.status != PENDING:
        raise BizError("该操作已处理，请勿重复提交", 409)
    if action.expires_at < datetime.now():
        _mark(db, action.id, EXPIRED, {"error": "已过期"})
        raise BizError("该操作已过期，请重新发起", 410)

    if not approve:
        if not _mark(db, action.id, CANCELLED, {"message": "管理员已取消"}, executed=True):
            raise BizError("该操作已处理，请勿重复提交", 409)
        db.refresh(action)
        return to_vo(action)

    claimed = db.execute(
        update(AiAction)
        .where(AiAction.id == action.id, AiAction.status == PENDING)
        .values(status=CONFIRMED)
    ).rowcount
    db.commit()
    if not claimed:
        raise BizError("该操作已处理，请勿重复提交", 409)

    try:
        result = _EXECUTORS[action.tool](db, dict(action.args_json or {}))
    except BizError as exc:
        db.rollback()
        _mark(db, action.id, FAILED, {"error": exc.message}, executed=True)
        raise
    except Exception as exc:
        db.rollback()
        logger.exception("[ai] 待确认动作执行失败 tool=%s", action.tool, exc_info=exc)
        _mark(db, action.id, FAILED, {"error": "执行失败"}, executed=True)
        raise BizError("操作执行失败，请稍后重试", 500) from None

    db.execute(
        update(AiAction)
        .where(AiAction.id == action.id)
        .values(executed_at=datetime.now(), result_json=jsonable_encoder(result))
    )
    db.commit()
    db.refresh(action)
    return to_vo(action)


def to_vo(action: AiAction) -> dict[str, Any]:
    """对外出参：token 供管理员二次确认。"""
    return {
        "id": action.id,
        "token": action.token,
        "tool": action.tool,
        "summary": action.summary,
        "status": action.status,
        "createdAt": action.created_at,
        "expiresAt": action.expires_at,
        "executedAt": action.executed_at,
        "result": action.result_json,
    }


def _mark(
    db: Session, action_id: int, status: str, result: dict[str, Any], executed: bool = False
) -> bool:
    """条件更新状态，返回是否抢到这次状态变更。"""
    values: dict[str, Any] = {"status": status, "result_json": result}
    if executed:
        values["executed_at"] = datetime.now()
    changed = db.execute(
        update(AiAction)
        .where(AiAction.id == action_id, AiAction.status == PENDING)
        .values(**values)
    ).rowcount
    db.commit()
    return bool(changed)


def _ship(db: Session, args: dict[str, Any]) -> dict[str, Any]:
    """发货：复用订单状态机。"""
    return order_service.ship(db, str(args.get("order_no") or ""))


def _cancel(db: Session, args: dict[str, Any]) -> dict[str, Any]:
    """取消订单：找到订单归属人后复用买家取消逻辑，保证库存回滚。"""
    order = db.scalar(
        select(Order).where(Order.order_no == str(args.get("order_no") or "")).limit(1)
    )
    if order is None:
        raise BizError("订单不存在", 404)
    return order_service.cancel(db, order.account_id, order.order_no)


def _shelf(db: Session, args: dict[str, Any]) -> dict[str, Any]:
    """上下架：复用后台批量上下架。"""
    product_id = int(args.get("product_id") or 0)
    off_shelf = bool(args.get("off_shelf"))
    affected = product_service.batch_shelf(db, [product_id], off_shelf)
    return {"productId": product_id, "offShelf": off_shelf, "updated": affected}


def _set_stock(db: Session, args: dict[str, Any]) -> dict[str, Any]:
    """改库存：按 SKU 设置后回算商品总库存。"""
    product = product_service.require(db, int(args.get("product_id") or 0))
    stock = int(args.get("stock") or 0)
    if stock < 0:
        raise BizError("库存不能为负数")
    skus = list(db.scalars(select(Sku).where(Sku.product_id == product.id).order_by(Sku.id.asc())))
    if not skus:
        raise BizError("该商品没有可售规格", 409)

    sku_id = args.get("sku_id")
    if sku_id:
        target = next((sku for sku in skus if sku.id == int(sku_id)), None)
        if target is None:
            raise BizError("SKU 不属于该商品", 400)
    elif len(skus) == 1:
        target = skus[0]
    else:
        raise BizError("该商品有多个规格，请指定 SKU", 400)

    target.stock = stock
    product.stock = sum(sku.stock or 0 for sku in skus)
    product.updated_at = datetime.now()
    db.commit()
    return {
        "productId": product.id,
        "skuId": target.id,
        "stock": stock,
        "totalStock": product.stock,
    }


_EXECUTORS: dict[str, Callable[[Session, dict[str, Any]], dict[str, Any]]] = {
    "ship_order": _ship,
    "cancel_order": _cancel,
    "update_product_status": _shelf,
    "update_stock": _set_stock,
}
