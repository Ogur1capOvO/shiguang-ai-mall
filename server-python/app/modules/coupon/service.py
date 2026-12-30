"""优惠券业务逻辑。"""

from datetime import date
from decimal import Decimal

from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.core.schemas import CamelModel
from app.db.models.marketing import Coupon
from app.support.money import text_of

ACTIVE = "进行中"
DISABLED = "已停用"


class CouponCreateRequest(CamelModel):
    """新建优惠券入参。"""

    threshold: Decimal = Decimal("0")
    minus: Decimal = Field(gt=0)
    start_at: date | None = None
    end_at: date | None = None


def coupon_vo(coupon: Coupon) -> dict:
    """优惠券出参。"""
    return {
        "id": coupon.id,
        "label": coupon.label,
        "threshold": coupon.threshold,
        "minus": coupon.minus,
        "status": coupon.status,
        "startAt": coupon.start_at,
        "endAt": coupon.end_at,
        "claimed": coupon.claimed or 0,
        "used": coupon.used or 0,
    }


def list_active(db: Session) -> list[dict]:
    """进行中的券，按门槛升序。"""
    stmt = (
        select(Coupon)
        .where(Coupon.status == ACTIVE)
        .order_by(Coupon.threshold.asc(), Coupon.id.asc())
    )
    return [coupon_vo(c) for c in db.scalars(stmt)]


def list_all(db: Session) -> list[dict]:
    """全部券（后台）。"""
    return [coupon_vo(c) for c in db.scalars(select(Coupon).order_by(Coupon.id.asc()))]


def create(db: Session, request: CouponCreateRequest) -> dict:
    """新建券：自动生成券名，门槛必须大于优惠金额。"""
    minus = request.minus
    if minus is None or minus <= 0:
        raise BizError("请填写有效的优惠金额")
    threshold = request.threshold or Decimal("0")
    if threshold > 0 and threshold <= minus:
        raise BizError("使用门槛需大于优惠金额")
    label = (
        f"满 {text_of(threshold)} 减 {text_of(minus)}"
        if threshold > 0
        else f"无门槛减 {text_of(minus)}"
    )
    coupon = Coupon(
        label=label,
        threshold=threshold,
        minus=minus,
        status=ACTIVE,
        start_at=request.start_at,
        end_at=request.end_at,
        claimed=0,
        used=0,
    )
    db.add(coupon)
    db.commit()
    return coupon_vo(coupon)


def toggle_status(db: Session, coupon_id: int) -> dict:
    """启用 / 停用切换。"""
    coupon = require(db, coupon_id)
    coupon.status = DISABLED if coupon.status == ACTIVE else ACTIVE
    db.commit()
    return coupon_vo(coupon)


def best_for(db: Session, amount: Decimal, preferred_id: int | None) -> dict | None:
    """挑最优惠的券：优先用指定券，否则选满足门槛且优惠最大的。"""
    active = list(db.scalars(select(Coupon).where(Coupon.status == ACTIVE)))
    if preferred_id is not None:
        preferred = next((c for c in active if c.id == preferred_id), None)
        if preferred is not None and amount >= preferred.threshold:
            return coupon_vo(preferred)
    candidates = [c for c in active if amount >= c.threshold]
    if not candidates:
        return None
    best = max(candidates, key=lambda c: c.minus)
    return coupon_vo(best)


def mark_used(db: Session, coupon_id: int | None) -> None:
    """核销：已领取与已使用各 +1。"""
    if coupon_id is None:
        return
    coupon = db.get(Coupon, coupon_id)
    if coupon is None:
        return
    coupon.used = (coupon.used or 0) + 1
    coupon.claimed = (coupon.claimed or 0) + 1


def require(db: Session, coupon_id: int) -> Coupon:
    """按 id 取券，不存在抛 404。"""
    coupon = db.get(Coupon, coupon_id)
    if coupon is None:
        raise BizError("优惠券不存在", 404)
    return coupon
