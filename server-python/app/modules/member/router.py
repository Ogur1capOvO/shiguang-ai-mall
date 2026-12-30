"""会员管理接口（/api/admin/members）。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core import response
from app.core.deps import require_admin
from app.db.session import get_db
from app.modules.member import service

router = APIRouter(
    prefix="/api/admin/members", tags=["会员管理"], dependencies=[Depends(require_admin)]
)


@router.get("")
def page_members(
    keyword: str | None = None,
    level: str | None = None,
    page: int = Query(default=1),
    size: int = Query(default=8),
    db: Session = Depends(get_db),
):
    """会员列表（含统计）。"""
    return response.ok(service.page(db, keyword, level, page, size))


@router.patch("/{account_id}/status")
def toggle_member(account_id: int, db: Session = Depends(get_db)):
    """启用 / 停用会员。"""
    vo = service.toggle_status(db, account_id)
    return response.ok(vo, "已恢复正常" if vo["status"] == "正常" else "已禁用")
