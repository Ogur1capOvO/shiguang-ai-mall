"""会员管理业务逻辑：账号 + 会员档案 + 订单聚合。"""

from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.core.pagination import clamp_page, page_payload
from app.db.models.account import Account
from app.db.models.order import Order
from app.db.models.setting import Member
from app.support.money import ZERO


def page(
    db: Session, keyword: str | None, level: str | None, page_no: int, size: int
) -> dict[str, Any]:
    """会员列表：按消费额倒序，内存分页（与原实现一致）。"""
    page_no, size = clamp_page(page_no, size)
    buyers = list(
        db.scalars(select(Account).where(Account.role == "user").order_by(Account.id.asc()))
    )
    members = {m.account_id: m for m in db.scalars(select(Member))}
    order_count: dict[int, int] = {}
    spent: dict[int, Decimal] = {}
    for order in db.scalars(select(Order).where(Order.status != "已取消")):
        order_count[order.account_id] = order_count.get(order.account_id, 0) + 1
        spent[order.account_id] = spent.get(order.account_id, ZERO) + (order.amount or ZERO)

    all_rows = [
        _member_vo(account, members.get(account.id), order_count, spent) for account in buyers
    ]
    if keyword and keyword.strip():
        kw = keyword.strip()
        all_rows = [
            row for row in all_rows if kw in (row["name"] or "") or kw in (row["phone"] or "")
        ]
    if level and level.strip():
        all_rows = [row for row in all_rows if row["level"] == level]

    all_rows.sort(key=lambda row: row["spent"], reverse=True)
    total = len(all_rows)
    start = min(total, max(0, (page_no - 1) * size))
    end = min(total, start + size)
    summary = {
        "total": len(buyers),
        "disabled": sum(1 for row in all_rows if row["status"] == "已禁用"),
        "spent": int(sum((row["spent"] for row in all_rows), ZERO)),
    }
    return page_payload(all_rows[start:end], total, page_no, size, summary)


def toggle_status(db: Session, account_id: int) -> dict[str, Any]:
    """启用 / 停用会员。"""
    account = db.get(Account, account_id)
    if account is None or account.role != "user":
        raise BizError("会员不存在", 404)
    account.status = "已禁用" if account.status == "正常" else "正常"
    db.commit()
    member = db.scalar(select(Member).where(Member.account_id == account_id).limit(1))
    return {
        "id": account.id,
        "accountId": account.id,
        "name": account.name,
        "phone": account.phone,
        "avatar": (account.name or "买")[:1],
        "level": member.level if member else "普通会员",
        "growth": member.growth if member else 0,
        "status": account.status,
        "orderCount": None,
        "spent": None,
        "createdAt": None,
    }


def _member_vo(
    account: Account,
    member: Member | None,
    order_count: dict[int, int],
    spent: dict[int, Decimal],
) -> dict[str, Any]:
    return {
        "id": account.id,
        "accountId": account.id,
        "name": account.name,
        "phone": account.phone,
        "avatar": (account.name or "买")[:1],
        "level": member.level if member else "普通会员",
        "growth": member.growth if member else 0,
        "status": account.status,
        "orderCount": order_count.get(account.id, 0),
        "spent": spent.get(account.id, ZERO),
        "createdAt": account.created_at.strftime("%Y-%m-%d") if account.created_at else "",
    }
