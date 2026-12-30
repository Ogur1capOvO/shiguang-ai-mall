"""优惠券接口：商城只读 + 后台管理。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core import response
from app.core.deps import require_admin
from app.db.session import get_db
from app.modules.coupon import service
from app.modules.coupon.service import ACTIVE, CouponCreateRequest

shop_router = APIRouter(prefix="/api/shop", tags=["商城"])
admin_router = APIRouter(
    prefix="/api/admin/coupons", tags=["优惠券"], dependencies=[Depends(require_admin)]
)


@shop_router.get("/coupons")
def shop_coupons(db: Session = Depends(get_db)):
    """买家侧可用券。"""
    return response.ok(service.list_active(db))


@admin_router.get("")
def admin_coupons(db: Session = Depends(get_db)):
    """后台券列表 + 统计。"""
    items = service.list_all(db)
    summary = {
        "total": len(items),
        "active": sum(1 for c in items if c["status"] == ACTIVE),
        "claimed": sum(c["claimed"] for c in items),
        "used": sum(c["used"] for c in items),
    }
    return response.ok({"list": items, "summary": summary})


@admin_router.post("")
def create_coupon(request: CouponCreateRequest, db: Session = Depends(get_db)):
    """新建优惠券。"""
    return response.ok(service.create(db, request), "优惠券已创建")


@admin_router.patch("/{coupon_id}/status")
def toggle_coupon(coupon_id: int, db: Session = Depends(get_db)):
    """启用 / 停用优惠券。"""
    vo = service.toggle_status(db, coupon_id)
    return response.ok(vo, "优惠券已启用" if vo["status"] == ACTIVE else "优惠券已停用")
