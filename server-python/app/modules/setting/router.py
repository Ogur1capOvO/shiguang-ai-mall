"""店铺设置接口（/api/admin/settings）。"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core import response
from app.core.deps import require_admin
from app.db.session import get_db
from app.modules.setting import service
from app.modules.setting.service import SettingsRequest

router = APIRouter(
    prefix="/api/admin/settings", tags=["店铺设置"], dependencies=[Depends(require_admin)]
)


@router.get("")
def get_settings(db: Session = Depends(get_db)):
    """读取设置。"""
    return response.ok(service.get(db))


@router.put("")
def update_settings(request: SettingsRequest, db: Session = Depends(get_db)):
    """保存设置。"""
    return response.ok(service.update(db, request), "设置已保存")
