"""订单状态机：集中定义状态、合法流转与提示语，业务代码不再散落字符串判断。"""

from app.core.errors import BizError
from app.db.models.order import Order

WAIT_PAY = "待付款"
WAIT_SHIP = "待发货"
SHIPPED = "已发货"
FINISHED = "已完成"
CANCELED = "已取消"

STATUSES = ["全部", WAIT_PAY, WAIT_SHIP, SHIPPED, FINISHED, CANCELED]

# 动作 → {源状态: 目标状态}
_TRANSITIONS: dict[str, dict[str, str]] = {
    "pay": {WAIT_PAY: WAIT_SHIP},
    "ship": {WAIT_SHIP: SHIPPED},
    "receive": {SHIPPED: FINISHED},
    "cancel": {WAIT_PAY: CANCELED, WAIT_SHIP: CANCELED},
    "close": {WAIT_PAY: CANCELED},
}

_MESSAGES: dict[str, str] = {
    "pay": "该订单当前状态不能支付",
    "ship": "该订单不是待发货状态",
    "receive": "该订单还不能确认收货",
    "cancel": "该订单当前状态不能取消",
    "close": "该订单当前状态不能关闭",
}


def transit(order: Order, action: str) -> str:
    """校验流转合法性并返回目标状态；非法流转抛 400。"""
    target = _TRANSITIONS.get(action, {}).get(order.status)
    if target is None:
        raise BizError(message_of(action))
    return target


def sources(action: str, target: str) -> list[str]:
    """能到达 target 的源状态，用于条件更新时锁定可用状态。"""
    return [source for source, to in _TRANSITIONS.get(action, {}).items() if to == target]


def message_of(action: str) -> str:
    """动作对应的非法流转提示语。"""
    return _MESSAGES.get(action, "该订单当前状态不能操作")
