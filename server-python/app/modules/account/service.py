"""账号管理业务逻辑（超级管理员）。"""

from datetime import datetime
from typing import Any

from sqlalchemy import case, delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.core.pagination import clamp_page, page_payload
from app.core.roles import ALL_ROLES, ROLE_ADMIN, ROLE_SUPER, ROLE_USER
from app.core.security import hash_password
from app.db.models.account import Account
from app.db.models.cart import CartItem
from app.db.models.setting import Member
from app.modules.account.schemas import AccountCreateRequest
from app.modules.auth.service import account_vo

STATUS_NORMAL = "正常"
STATUS_DISABLED = "已禁用"

# 列表排序：超管 → 管理员 → 买家
_ROLE_ORDER = case((Account.role == ROLE_SUPER, 0), (Account.role == ROLE_ADMIN, 1), else_=2)


def page(
    db: Session, keyword: str | None, role: str | None, page_no: int, size: int
) -> dict[str, Any]:
    """账号分页：超管 / 管理员优先，附带角色 / 状态统计。"""
    page_no, size = clamp_page(page_no, size)
    query = select(Account)
    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        query = query.where(
            or_(Account.account.like(kw), Account.name.like(kw), Account.phone.like(kw))
        )
    if role in ALL_ROLES:
        query = query.where(Account.role == role)

    query = query.order_by(_ROLE_ORDER, Account.id.asc())
    total = int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)
    accounts = list(db.scalars(query.limit(size).offset((page_no - 1) * size)))
    summary = {
        "total": _count(db),
        "supers": _count(db, Account.role == ROLE_SUPER),
        "admins": _count(db, Account.role == ROLE_ADMIN),
        "users": _count(db, Account.role == ROLE_USER),
        "disabled": _count(db, Account.status == STATUS_DISABLED),
    }
    return page_payload([account_vo(a) for a in accounts], total, page_no, size, summary)


def create(db: Session, request: AccountCreateRequest) -> dict[str, Any]:
    """新建账号，账号名唯一。"""
    account = request.account.strip()
    if _exists(db, account):
        raise BizError("该账号已存在", 409)
    entity = Account(
        account=account,
        password=hash_password(request.password),
        name=request.name.strip() if request.name and request.name.strip() else account,
        role=request.role,
        phone=request.phone.strip() if request.phone and request.phone.strip() else "",
        status=STATUS_NORMAL,
    )
    db.add(entity)
    db.commit()
    return account_vo(entity)


def delete_account(db: Session, account_id: int, operator_id: int) -> None:
    """删除账号：不能删自己，且至少保留一个超管 / 管理员；连带清理会员档案与购物车。"""
    target = _require(db, account_id)
    if target.id == operator_id:
        raise BizError("不能删除当前登录的账号")
    _guard_last_role(db, target, "删除")
    db.execute(delete(Member).where(Member.account_id == account_id))
    db.execute(delete(CartItem).where(CartItem.account_id == account_id))
    db.delete(target)
    db.commit()


def update_status(
    db: Session, account_id: int, status: str | None, operator_id: int
) -> dict[str, Any]:
    """启用 / 停用账号。"""
    target = _require(db, account_id)
    next_status = STATUS_NORMAL if status == STATUS_NORMAL else STATUS_DISABLED
    if target.id == operator_id and next_status == STATUS_DISABLED:
        raise BizError("不能停用当前登录的账号")
    if next_status == STATUS_DISABLED:
        _guard_last_role(db, target, "停用")
    target.status = next_status
    target.updated_at = datetime.now()
    db.commit()
    return account_vo(target)


def update_role(db: Session, account_id: int, role: str, operator_id: int) -> dict[str, Any]:
    """修改账号角色：不能改自己，且不能把最后一个超管降级。"""
    target = _require(db, account_id)
    if role not in ALL_ROLES:
        raise BizError("角色不合法")
    if target.id == operator_id:
        raise BizError("不能修改当前登录账号的角色")
    if target.role == role:
        return account_vo(target)
    # 只有「最后一个超管被降级」才危险；普通管理员降级后仍有超管兜底
    if target.role == ROLE_SUPER and _count(db, Account.role == ROLE_SUPER) <= 1:
        raise BizError("至少要保留一个超级管理员账号，无法降级")
    target.role = role
    target.updated_at = datetime.now()
    db.commit()
    return account_vo(target)


def reset_password(db: Session, account_id: int, password: str, operator_id: int) -> None:
    """重置他人密码：写 pwd_changed_at，使该账号所有旧票据立即失效。"""
    target = _require(db, account_id)
    if target.id == operator_id:
        raise BizError("不能重置当前登录账号的密码")
    now = datetime.now()
    target.password = hash_password(password)
    target.pwd_changed_at = now
    target.updated_at = now
    db.commit()


def _guard_last_role(db: Session, target: Account, action: str) -> None:
    """超管 / 管理员至少要保留一个可用账号，防止把自己锁在门外。"""
    if target.role == ROLE_SUPER and _count(db, Account.role == ROLE_SUPER) <= 1:
        raise BizError(f"至少要保留一个超级管理员账号，无法{action}")
    if target.role == ROLE_ADMIN and _count(db, Account.role == ROLE_ADMIN) <= 1:
        raise BizError(f"至少要保留一个管理员账号，无法{action}")


def _require(db: Session, account_id: int) -> Account:
    target = db.get(Account, account_id)
    if target is None:
        raise BizError("账号不存在", 404)
    return target


def _exists(db: Session, account: str) -> bool:
    return bool(
        db.scalar(select(func.count()).select_from(Account).where(Account.account == account))
    )


def _count(db: Session, *conditions: Any) -> int:
    stmt = select(func.count()).select_from(Account)
    if conditions:
        stmt = stmt.where(*conditions)
    return int(db.scalar(stmt) or 0)
