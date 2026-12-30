"""审计日志查询：按时间 / 操作人 / 方法 / 状态筛选后台写操作记录。"""

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.core.pagination import clamp_page, page_payload
from app.db.models.account import Account
from app.db.models.audit import AuditLog

DATE_FORMAT = "%Y-%m-%d"


def page(
    db: Session,
    keyword: str | None,
    method: str | None,
    status: int | None,
    start_date: str | None,
    end_date: str | None,
    page_no: int,
    size: int,
) -> dict[str, Any]:
    """分页查询审计日志，附带成功 / 失败统计。"""
    page_no, size = clamp_page(page_no, size)
    conditions: list[ColumnElement[bool]] = []

    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        conditions.append(
            or_(AuditLog.path.like(kw), Account.account.like(kw), Account.name.like(kw))
        )
    if method and method.strip():
        conditions.append(AuditLog.method == method.strip().upper())
    if status is not None:
        conditions.append(AuditLog.status == status)

    start = _parse_date(start_date, "开始日期")
    end = _parse_date(end_date, "结束日期")
    if start is not None:
        conditions.append(AuditLog.created_at >= start)
    if end is not None:
        conditions.append(AuditLog.created_at < end + timedelta(days=1))

    total = _count(db, *conditions)
    failed = _count(db, *conditions, AuditLog.status >= 400)

    query = (
        select(AuditLog, Account.account, Account.name)
        .outerjoin(Account, Account.id == AuditLog.account_id)
        .where(*conditions)
        .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .limit(size)
        .offset((page_no - 1) * size)
    )
    items = [_row_vo(row, account, name) for row, account, name in db.execute(query).all()]
    summary = {"total": total, "success": total - failed, "failed": failed}
    return page_payload(items, total, page_no, size, summary)


def _row_vo(row: AuditLog, account: str | None, name: str | None) -> dict[str, Any]:
    """单条审计记录出参（camelCase 与前端一致）。"""
    return {
        "id": row.id,
        "requestId": row.request_id,
        "accountId": row.account_id,
        "account": account or "",
        "name": name or "",
        "method": row.method,
        "path": row.path,
        "status": row.status,
        "ip": row.ip,
        "costMs": row.cost_ms,
        "createdAt": row.created_at,
    }


def _count(db: Session, *conditions: ColumnElement[bool]) -> int:
    stmt = (
        select(func.count())
        .select_from(AuditLog)
        .outerjoin(Account, Account.id == AuditLog.account_id)
    )
    if conditions:
        stmt = stmt.where(*conditions)
    return int(db.scalar(stmt) or 0)


def _parse_date(value: str | None, label: str) -> datetime | None:
    """解析 YYYY-MM-DD，空值返回 None，格式非法抛业务异常。"""
    if not value or not value.strip():
        return None
    try:
        return datetime.strptime(value.strip(), DATE_FORMAT)
    except ValueError:
        raise BizError(f"{label}格式应为 YYYY-MM-DD") from None
