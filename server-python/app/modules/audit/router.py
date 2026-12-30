"""审计日志接口（/api/admin/audit-logs，仅超级管理员）。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core import response
from app.core.deps import require_super_admin
from app.db.session import get_db
from app.modules.audit import service

router = APIRouter(
    prefix="/api/admin/audit-logs",
    tags=["审计日志"],
    dependencies=[Depends(require_super_admin)],
)


@router.get("")
def page_audit_logs(
    keyword: str | None = None,
    method: str | None = None,
    status: int | None = None,
    start_date: str | None = Query(default=None, alias="startDate"),
    end_date: str | None = Query(default=None, alias="endDate"),
    page: int = Query(default=1),
    size: int = Query(default=8),
    db: Session = Depends(get_db),
):
    """审计日志列表（含成功 / 失败统计）。"""
    data = service.page(db, keyword, method, status, start_date, end_date, page, size)
    return response.ok(data)
