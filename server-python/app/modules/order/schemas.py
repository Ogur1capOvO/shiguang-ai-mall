"""订单入参模型。"""

from app.core.schemas import CamelModel


class CreateOrderRequest(CamelModel):
    """提交订单：结算购物车里「已勾选」的商品，可选一张优惠券。"""

    coupon_id: int | None = None
    receiver_name: str | None = None
    receiver_phone: str | None = None
    address: str | None = None
    remark: str | None = None
