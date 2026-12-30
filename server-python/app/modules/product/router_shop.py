"""商城商品接口（/api/shop，匿名可访问）。"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core import response
from app.db.session import get_db
from app.modules.product import service_shop

router = APIRouter(prefix="/api/shop", tags=["商城"])


@router.get("/home")
def shop_home(db: Session = Depends(get_db)):
    """首页聚合数据。"""
    return response.ok(service_shop.home(db))


@router.get("/filters")
def shop_filters(db: Session = Depends(get_db)):
    """列表页筛选项。"""
    return response.ok(service_shop.filters(db))


@router.get("/products/recommend")
def shop_recommend(
    size: int = Query(default=4),
    exclude_id: int | None = Query(default=None, alias="excludeId"),
    db: Session = Depends(get_db),
):
    """推荐商品。"""
    return response.ok(service_shop.recommend(db, size, exclude_id))


@router.get("/products")
def shop_products(
    keyword: str | None = None,
    category: str | None = None,
    price: str | None = None,
    brand: str | None = None,
    service: str | None = None,
    tag: str | None = None,
    sort: str | None = None,
    page: int = Query(default=1),
    size: int = Query(default=8),
    db: Session = Depends(get_db),
):
    """商品列表。"""
    return response.ok(
        service_shop.page(db, keyword, category, price, brand, service, tag, sort, page, size)
    )


@router.get("/products/{product_id}")
def shop_product_detail(product_id: int, db: Session = Depends(get_db)):
    """商品详情。"""
    return response.ok(service_shop.detail(db, product_id))
