"""ORM 模型统一导出，供建表与 Alembic 使用。"""

from app.db.models.account import Account, LoginLog
from app.db.models.ai import AiAction
from app.db.models.audit import AuditLog
from app.db.models.cart import CartItem
from app.db.models.catalog import Category, Product, ProductImage, ProductSpec, Sku
from app.db.models.idempotency import Idempotency
from app.db.models.marketing import Coupon
from app.db.models.order import Order, OrderItem
from app.db.models.setting import Member, ShopSetting

__all__ = [
    "Account",
    "AiAction",
    "AuditLog",
    "CartItem",
    "Category",
    "Coupon",
    "Idempotency",
    "LoginLog",
    "Member",
    "Order",
    "OrderItem",
    "Product",
    "ProductImage",
    "ProductSpec",
    "ShopSetting",
    "Sku",
]
