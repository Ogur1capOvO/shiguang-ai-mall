"""金额工具：统一 Decimal 口径，避免浮点误差。"""

from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0.00")


def nz(value: Decimal | None) -> Decimal:
    """None 视为 0。"""
    return value if value is not None else ZERO


def text_of(value: Decimal) -> str:
    """去掉无意义的小数零：300.00 → 300、99.50 → 99.5。"""
    return format(value.quantize(Decimal("0.01")).normalize(), "f")


def percent(part: Decimal, total: Decimal) -> int:
    """占比取整（四舍五入），total 为 0 时返回 0。"""
    if total == 0:
        return 0
    return int((part * 100 / total).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
