"""后台商品接口（/api/admin/products）。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core import response
from app.core.deps import require_admin
from app.db.session import get_db
from app.modules.product import service_admin
from app.modules.product.schemas import (
    BatchDeleteRequest,
    BatchShelfRequest,
    ProductRequest,
)

router = APIRouter(
    prefix="/api/admin/products", tags=["商品管理"], dependencies=[Depends(require_admin)]
)


@router.get("")
def page_products(
    keyword: str | None = None,
    category_id: int | None = Query(default=None, alias="categoryId"),
    status: str | None = None,
    sort: str | None = None,
    page: int = Query(default=1),
    size: int = Query(default=8),
    db: Session = Depends(get_db),
):
    """商品列表（含统计）。"""
    return response.ok(service_admin.page(db, keyword, category_id, status, sort, page, size))


@router.get("/{product_id}")
def product_detail(product_id: int, db: Session = Depends(get_db)):
    """商品详情。"""
    return response.ok(service_admin.detail(db, product_id))


@router.post("")
def create_product(request: ProductRequest, db: Session = Depends(get_db)):
    """新增商品。"""
    return response.ok(service_admin.create(db, request), "新增商品成功")


@router.put("/{product_id}")
def update_product(product_id: int, request: ProductRequest, db: Session = Depends(get_db)):
    """保存商品。"""
    return response.ok(service_admin.update(db, product_id, request), "商品已保存")


@router.delete("/{product_id}")
def delete_product(product_id: int, db: Session = Depends(get_db)):
    """删除商品。"""
    service_admin.delete_product(db, product_id)
    return response.ok(None, "已删除商品")


@router.patch("/{product_id}/shelf")
def toggle_shelf(product_id: int, db: Session = Depends(get_db)):
    """上架 / 下架切换。"""
    vo = service_admin.toggle_shelf(db, product_id)
    return response.ok(vo, "已下架" if vo["offShelf"] else "已上架")


@router.post("/batch/shelf")
def batch_shelf(request: BatchShelfRequest, db: Session = Depends(get_db)):
    """批量上下架。"""
    count = service_admin.batch_shelf(db, request.ids, request.off_shelf)
    action = "已下架 " if request.off_shelf else "已上架 "
    return response.ok({"count": count}, f"{action}{count} 件商品")


@router.post("/batch/delete")
def batch_delete(request: BatchDeleteRequest, db: Session = Depends(get_db)):
    """批量删除。"""
    count = service_admin.batch_delete(db, request.ids)
    return response.ok({"count": count}, f"已删除 {count} 件商品")
