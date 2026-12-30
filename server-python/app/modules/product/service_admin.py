"""后台商品管理逻辑。"""

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, func, or_, select
from sqlalchemy import update as sql_update
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.core.pagination import clamp_page, page_payload
from app.db.models.catalog import Product, ProductImage, ProductSpec, Sku
from app.modules.category import service as category_service
from app.modules.product import assembler
from app.modules.product.schemas import ProductRequest

LOW_STOCK_LINE = 100


def page(
    db: Session,
    keyword: str | None,
    category_id: int | None,
    status: str | None,
    sort: str | None,
    page_no: int,
    size: int,
) -> dict[str, Any]:
    """后台商品列表 + 概览统计。"""
    page_no, size = clamp_page(page_no, size)
    query = select(Product)

    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        query = query.where(
            or_(Product.name.like(kw), Product.sku.like(kw), Product.brand.like(kw))
        )
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    if status:
        match status:
            case "已下架":
                query = query.where(Product.off_shelf.is_(True))
            case "缺货":
                query = query.where(Product.off_shelf.is_(False), Product.stock <= 0)
            case "低库存":
                query = query.where(
                    Product.off_shelf.is_(False),
                    Product.stock > 0,
                    Product.stock < LOW_STOCK_LINE,
                )
            case "在售":
                query = query.where(Product.off_shelf.is_(False), Product.stock >= LOW_STOCK_LINE)

    match sort or "":
        case "sales":
            query = query.order_by(Product.sales.desc())
        case "price":
            query = query.order_by(Product.price.desc())
        case "stock":
            query = query.order_by(Product.stock.asc())
        case _:
            query = query.order_by(Product.id.asc())

    total = int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)
    products = list(db.scalars(query.limit(size).offset((page_no - 1) * size)))
    summary = {
        "total": _count(db),
        "onSale": _count(db, Product.off_shelf.is_(False)),
        "outOfStock": _count(db, Product.stock <= 0),
    }
    return page_payload(
        [assembler.product_vo(db, item) for item in products], total, page_no, size, summary
    )


def detail(db: Session, product_id: int) -> dict[str, Any]:
    """后台商品详情。"""
    return assembler.product_vo(db, require(db, product_id))


def create(db: Session, request: ProductRequest) -> dict[str, Any]:
    """新增商品：SKU 编码冲突返回 409，子表全量写入后回算价格与库存。"""
    category_service.require_exists(db, request.category_id)
    entity = Product()
    _apply(entity, request)
    entity.sku = entity.sku or f"SG-{datetime.now():%Y%m%d%H%M%S}"
    exists = db.scalar(select(func.count()).select_from(Product).where(Product.sku == entity.sku))
    if exists:
        raise BizError("SKU 编码已存在", 409)
    entity.sales = 0
    entity.stock = request.stock or 0
    db.add(entity)
    db.flush()

    _save_children(db, entity, request)
    _recalc_price_and_stock(db, entity)
    db.commit()
    return assembler.product_vo(db, entity)


def update(db: Session, product_id: int, request: ProductRequest) -> dict[str, Any]:
    """编辑商品：子表全量替换。"""
    entity = require(db, product_id)
    category_service.require_exists(db, request.category_id)
    _apply(entity, request)
    entity.sku = entity.sku or f"SG-{datetime.now():%Y%m%d%H%M%S}"
    entity.updated_at = datetime.now()
    db.flush()

    _save_children(db, entity, request)
    _recalc_price_and_stock(db, entity)
    db.commit()
    return assembler.product_vo(db, entity)


def delete_product(db: Session, product_id: int) -> None:
    """删除商品及其图集 / 规格 / SKU。"""
    require(db, product_id)
    _remove_children(db, [product_id])
    db.execute(delete(Product).where(Product.id == product_id))
    db.commit()


def toggle_shelf(db: Session, product_id: int) -> dict[str, Any]:
    """上下架切换。"""
    entity = require(db, product_id)
    entity.off_shelf = not bool(entity.off_shelf)
    entity.updated_at = datetime.now()
    db.commit()
    return assembler.product_vo(db, entity)


def batch_shelf(db: Session, ids: list[int], off_shelf: bool) -> int:
    """批量上下架，返回影响行数。"""
    if not ids:
        raise BizError("请先选择商品")
    result = db.execute(
        sql_update(Product)
        .where(Product.id.in_(ids))
        .values(off_shelf=off_shelf, updated_at=datetime.now())
    )
    db.commit()
    return int(result.rowcount or 0)


def batch_delete(db: Session, ids: list[int]) -> int:
    """批量删除商品。"""
    if not ids:
        raise BizError("请先选择商品")
    _remove_children(db, ids)
    result = db.execute(delete(Product).where(Product.id.in_(ids)))
    db.commit()
    return int(result.rowcount or 0)


def require(db: Session, product_id: int) -> Product:
    """按 id 取商品，不存在抛 404。"""
    entity = db.get(Product, product_id)
    if entity is None:
        raise BizError("商品不存在", 404)
    return entity


def _apply(entity: Product, request: ProductRequest) -> None:
    """把入参写到实体上（不含子表）。"""
    entity.sku = request.sku.strip() if request.sku else None
    entity.name = request.name.strip()
    entity.subtitle = request.subtitle
    entity.brand = request.brand
    entity.category_id = request.category_id
    entity.price = request.price
    entity.market_price = request.market_price or request.price
    entity.off_shelf = bool(request.off_shelf)
    entity.tags = assembler.join_csv(request.tags)
    entity.services = assembler.join_csv(request.services)
    entity.description = request.description
    if entity.stock is None:
        entity.stock = request.stock or 0


def _save_children(db: Session, product: Product, request: ProductRequest) -> None:
    """图集 / 规格 / SKU 全量替换。"""
    _remove_children(db, [product.id])

    for sort_no, url in enumerate([u for u in (request.images or []) if u and u.strip()]):
        db.add(ProductImage(product_id=product.id, url=url.strip(), sort_no=sort_no))

    for sort_no, spec in enumerate([s for s in (request.specs or []) if s.name and s.name.strip()]):
        db.add(
            ProductSpec(
                product_id=product.id,
                name=spec.name.strip(),
                values_json=[value.model_dump() for value in spec.values],
                sort_no=sort_no,
            )
        )

    if request.skus:
        for sku in request.skus:
            db.add(
                Sku(
                    product_id=product.id,
                    spec_key=assembler.build_spec_key(sku.spec),
                    price=sku.price if sku.price is not None else product.price,
                    stock=sku.stock or 0,
                    enabled=True if sku.enabled is None else sku.enabled,
                )
            )
    else:
        db.add(
            Sku(
                product_id=product.id,
                spec_key="默认",
                price=product.price,
                stock=product.stock or 0,
                enabled=True,
            )
        )
    db.flush()


def _remove_children(db: Session, product_ids: list[int]) -> None:
    for model in (ProductImage, ProductSpec, Sku):
        db.execute(delete(model).where(model.product_id.in_(product_ids)))


def _recalc_price_and_stock(db: Session, product: Product) -> None:
    """库存取各 SKU 之和，售价取最低 SKU 价。"""
    items = list(db.scalars(select(Sku).where(Sku.product_id == product.id)))
    if not items:
        return
    product.stock = sum(item.stock or 0 for item in items)
    positive = [
        item.price for item in items if item.price is not None and item.price > Decimal("0")
    ]
    min_price = min(positive) if positive else product.price
    product.price = min_price
    if product.market_price is None or product.market_price < min_price:
        product.market_price = min_price


def _count(db: Session, *conditions: Any) -> int:
    stmt = select(func.count()).select_from(Product)
    if conditions:
        stmt = stmt.where(*conditions)
    return int(db.scalar(stmt) or 0)
