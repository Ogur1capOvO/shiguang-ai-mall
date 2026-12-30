"""分类管理接口（/api/admin/categories）。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core import response
from app.core.deps import require_admin
from app.db.session import get_db
from app.modules.category import service
from app.modules.category.schemas import CategoryRequest

router = APIRouter(
    prefix="/api/admin/categories", tags=["分类管理"], dependencies=[Depends(require_admin)]
)


@router.get("")
def list_categories(db: Session = Depends(get_db)):
    """分类列表 + 概览统计。"""
    items = service.list_all(db)
    summary = {
        "total": len(items),
        "enabled": sum(1 for c in items if c["enabled"]),
        "products": sum(c["productCount"] for c in items),
    }
    return response.ok({"list": items, "summary": summary})


@router.post("")
def create_category(request: CategoryRequest, db: Session = Depends(get_db)):
    """新增分类。"""
    return response.ok(service.create(db, request), "分类已创建")


@router.put("/{category_id}")
def update_category(category_id: int, request: CategoryRequest, db: Session = Depends(get_db)):
    """保存分类。"""
    return response.ok(service.update(db, category_id, request), "分类已保存")


@router.patch("/{category_id}/move")
def move_category(category_id: int, dir: int = Query(default=-1), db: Session = Depends(get_db)):
    """上移 / 下移分类。"""
    service.move(db, category_id, dir)
    return response.ok(None, "已上移" if dir < 0 else "已下移")


@router.delete("/{category_id}")
def delete_category(category_id: int, db: Session = Depends(get_db)):
    """删除分类。"""
    service.delete(db, category_id)
    return response.ok(None, "分类已删除")
