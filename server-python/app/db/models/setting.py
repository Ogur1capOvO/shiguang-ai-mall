"""会员档案与店铺设置。"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Member(Base):
    """会员档案 sp_member，与 sys_account 一对一。"""

    __tablename__ = "sp_member"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    account_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    level: Mapped[str] = mapped_column(String(16), nullable=False, default="普通会员")
    growth: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    collect: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    footprint: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    addresses: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.now)


class ShopSetting(Base):
    """店铺设置 sp_shop_setting，单行表 id 固定为 1。"""

    __tablename__ = "sp_shop_setting"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False, default="拾光市集")
    slogan: Mapped[str | None] = mapped_column(String(128), nullable=True)
    service_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    work_time: Mapped[str | None] = mapped_column(String(64), nullable=True)
    free_ship_threshold: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("99.00")
    )
    shipping_fee: Mapped[Decimal] = mapped_column(
        Numeric(10, 2), nullable=False, default=Decimal("8.00")
    )
    no_reason_days: Mapped[int] = mapped_column(Integer, nullable=False, default=7)
    auto_confirm_days: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    stock_warn: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    allow_guest_cart: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    invoice: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    remark: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
