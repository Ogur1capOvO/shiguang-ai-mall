"""后台订单接口（/api/admin/orders）。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core import response
from app.core.deps import require_admin
from app.db.session import get_db
from app.modules.order import service

router = APIRouter(
    prefix="/api/admin/orders", tags=["订单管理"], dependencies=[Depends(require_admin)]
)


@router.get("")
def page_orders(
    status: str | None = None,
    keyword: str | None = None,
    page: int = Query(default=1),
    size: int = Query(default=8),
    db: Session = Depends(get_db),
):
    """订单列表（含各状态数量）。"""
    return response.ok(service.admin_page(db, status, keyword, page, size))


@router.get("/{order_no}")
def order_detail(order_no: str, db: Session = Depends(get_db)):
    """订单详情。"""
    return response.ok(service.by_no(db, order_no))


@router.patch("/{order_no}/ship")
def ship_order(order_no: str, db: Session = Depends(get_db)):
    """发货。"""
    return response.ok(service.ship(db, order_no), "订单已发货")


@router.patch("/{order_no}/urge")
def urge_order(order_no: str, db: Session = Depends(get_db)):
    """催付提醒（演示）。"""
    return response.ok(service.urge(db, order_no), "已发送催付提醒（演示）")


@router.delete("/{order_no}")
def delete_order(order_no: str, db: Session = Depends(get_db)):
    """删除订单。"""
    service.delete_order(db, order_no)
    return response.ok(None, "订单已删除")
