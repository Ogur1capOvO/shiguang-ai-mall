"""店铺设置模块。"""

from datetime import datetime
from decimal import Decimal

from pydantic import Field
from sqlalchemy.orm import Session

from app.core.schemas import CamelModel
from app.db.models.setting import ShopSetting

SETTING_ID = 1
DEFAULTS = {
    "name": "拾光市集",
    "slogan": "让每一次开箱，都值得期待",
    "service_phone": "400-820-1024",
    "work_time": "每天 09:00 - 21:00",
    "free_ship_threshold": Decimal("99"),
    "shipping_fee": Decimal("8"),
    "no_reason_days": 7,
    "auto_confirm_days": 10,
    "stock_warn": 100,
    "allow_guest_cart": True,
    "invoice": True,
    "remark": "秋季焕新活动期间，全场满 300 减 50。",
}


class SettingsRequest(CamelModel):
    """保存店铺设置入参。"""

    name: str = Field(min_length=1, max_length=64)
    slogan: str | None = None
    service_phone: str | None = None
    work_time: str | None = None
    free_ship_threshold: Decimal | None = Field(default=None, ge=0)
    shipping_fee: Decimal | None = Field(default=None, ge=0)
    no_reason_days: int | None = None
    auto_confirm_days: int | None = None
    stock_warn: int | None = None
    allow_guest_cart: bool | None = None
    invoice: bool | None = None
    remark: str | None = None


def setting_vo(setting: ShopSetting) -> dict:
    """店铺设置出参。"""
    return {
        "id": setting.id,
        "name": setting.name,
        "slogan": setting.slogan,
        "servicePhone": setting.service_phone,
        "workTime": setting.work_time,
        "freeShipThreshold": setting.free_ship_threshold,
        "shippingFee": setting.shipping_fee,
        "noReasonDays": setting.no_reason_days,
        "autoConfirmDays": setting.auto_confirm_days,
        "stockWarn": setting.stock_warn,
        "allowGuestCart": bool(setting.allow_guest_cart),
        "invoice": bool(setting.invoice),
        "remark": setting.remark,
        "updatedAt": setting.updated_at,
    }


def get(db: Session) -> dict:
    """读取设置，缺失时写入默认值。"""
    setting = db.get(ShopSetting, SETTING_ID)
    if setting is not None:
        return setting_vo(setting)
    setting = ShopSetting(id=SETTING_ID, **DEFAULTS, updated_at=datetime.now())
    db.add(setting)
    db.commit()
    return setting_vo(setting)


def update(db: Session, request: SettingsRequest) -> dict:
    """保存设置；未传的数值字段保持原值。"""
    setting = db.get(ShopSetting, SETTING_ID)
    if setting is None:
        setting = ShopSetting(id=SETTING_ID, **DEFAULTS)
        db.add(setting)

    setting.name = request.name.strip()
    setting.slogan = request.slogan
    setting.service_phone = request.service_phone
    setting.work_time = request.work_time
    if request.free_ship_threshold is not None:
        setting.free_ship_threshold = request.free_ship_threshold
    if request.shipping_fee is not None:
        setting.shipping_fee = request.shipping_fee
    if request.no_reason_days is not None:
        setting.no_reason_days = request.no_reason_days
    if request.auto_confirm_days is not None:
        setting.auto_confirm_days = request.auto_confirm_days
    if request.stock_warn is not None:
        setting.stock_warn = request.stock_warn
    if request.allow_guest_cart is not None:
        setting.allow_guest_cart = request.allow_guest_cart
    if request.invoice is not None:
        setting.invoice = request.invoice
    setting.remark = request.remark
    setting.updated_at = datetime.now()
    db.commit()
    return setting_vo(setting)
