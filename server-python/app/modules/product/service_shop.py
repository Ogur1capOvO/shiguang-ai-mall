"""商城端商品读逻辑（匿名可访问，只返回在售商品）。"""

from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.core.pagination import clamp_page, page_payload
from app.db.models.catalog import Category, Product
from app.modules.category import service as category_service
from app.modules.coupon import service as coupon_service
from app.modules.product import assembler

PRICE_RANGES = [
    {"label": "¥0 - ¥199", "value": "0-199"},
    {"label": "¥200 - ¥499", "value": "200-499"},
    {"label": "¥500 - ¥999", "value": "500-999"},
    {"label": "¥1000 以上", "value": "1000-"},
]


def _on_sale() -> Select:
    return select(Product).where(Product.off_shelf.is_(False))


def home(db: Session) -> dict[str, Any]:
    """首页一次性返回：分类、热销、特惠、新品、可领优惠券。"""
    hot = db.scalars(_on_sale().where(Product.stock > 0).order_by(Product.sales.desc()).limit(8))
    deals = assembler.cards_of(
        db,
        list(
            db.scalars(
                _on_sale()
                .where(Product.stock > 0, Product.tags.like("%特价%"))
                .order_by(Product.sales.desc())
                .limit(4)
            )
        ),
    )
    if len(deals) < 4:
        picked = {card["id"] for card in deals}
        filler = db.scalars(
            _on_sale().where(Product.stock > 0).order_by(Product.price.asc()).limit(8)
        )
        for card in assembler.cards_of(db, list(filler)):
            if len(deals) >= 4:
                break
            if card["id"] not in picked:
                deals.append(card)
    fresh = db.scalars(_on_sale().where(Product.stock > 0).order_by(Product.id.desc()).limit(4))
    return {
        "categories": category_service.list_enabled(db),
        "hot": assembler.cards_of(db, list(hot)),
        "deals": deals,
        "fresh": assembler.cards_of(db, list(fresh)),
        "coupons": coupon_service.list_active(db),
    }


def filters(db: Session) -> dict[str, Any]:
    """列表页筛选项：分类、品牌、服务、价格区间。"""
    categories = [
        {"id": c["id"], "name": c["name"], "iconText": c["iconText"], "color": c["color"]}
        for c in category_service.list_enabled(db)
    ]
    brands: set[str] = set()
    services: set[str] = set()
    for product in db.scalars(_on_sale()):
        if product.brand and product.brand.strip():
            brands.add(product.brand.strip())
        if product.services and product.services.strip():
            services.update(assembler.split_csv(product.services))
    return {
        "categories": categories,
        "brands": list(brands),
        "services": list(services),
        "priceRanges": PRICE_RANGES,
    }


def page(
    db: Session,
    keyword: str | None,
    category: str | None,
    price: str | None,
    brand: str | None,
    service: str | None,
    tag: str | None,
    sort: str | None,
    page_no: int,
    size: int,
) -> dict[str, Any]:
    """商城商品列表：关键字 / 分类名 / 价格区间 / 品牌 / 服务 / 角标 + 排序。"""
    page_no, size = clamp_page(page_no, size)
    query = _on_sale()

    if keyword and keyword.strip():
        kw = f"%{keyword.strip()}%"
        query = query.where(
            or_(
                Product.name.like(kw),
                Product.subtitle.like(kw),
                Product.brand.like(kw),
                Product.sku.like(kw),
            )
        )
    if category and category.strip() and category != "全部商品":
        target = db.scalar(select(Category).where(Category.name == category.strip()).limit(1))
        if target is None:
            return page_payload([], 0, 1, max(1, size))
        query = query.where(Product.category_id == target.id)
    if price and price.strip():
        low_text, _, high_text = price.partition("-")
        low = _to_decimal(low_text)
        query = query.where(Product.price >= low)
        if high_text.strip():
            query = query.where(Product.price <= _to_decimal(high_text))
    if brand and brand.strip():
        query = query.where(Product.brand == brand.strip())
    if service and service.strip():
        query = query.where(Product.services.like(f"%{service.strip()}%"))
    if tag and tag.strip():
        query = query.where(Product.tags.like(f"%{tag.strip()}%"))

    match sort or "":
        case "price-asc":
            query = query.order_by(Product.price.asc())
        case "price-desc":
            query = query.order_by(Product.price.desc())
        case "new":
            query = query.order_by(Product.id.desc())
        case "random":
            query = query.order_by(func.rand())
        case _:
            query = query.order_by(Product.sales.desc())

    total = int(db.scalar(select(func.count()).select_from(query.subquery())) or 0)
    products = list(db.scalars(query.limit(size).offset((page_no - 1) * size)))
    return page_payload(assembler.cards_of(db, products), total, page_no, size)


def detail(db: Session, product_id: int) -> dict[str, Any]:
    """商品详情 + 猜你喜欢；已下架仍可查看。"""
    product = db.get(Product, product_id)
    if product is None:
        raise BizError("商品不存在或已下架", 404)

    similar = list(
        db.scalars(
            _on_sale()
            .where(
                Product.category_id == product.category_id,
                Product.id != product_id,
                Product.stock > 0,
            )
            .order_by(Product.sales.desc())
            .limit(4)
        )
    )
    if not similar:
        similar = list(
            db.scalars(
                _on_sale()
                .where(Product.id != product_id, Product.stock > 0)
                .order_by(Product.sales.desc())
                .limit(4)
            )
        )
    return {
        "product": assembler.product_vo(db, product),
        "recommend": assembler.cards_of(db, similar),
    }


def recommend(db: Session, size: int, exclude_id: int | None) -> list[dict[str, Any]]:
    """推荐位商品。"""
    limit = max(1, min(20, size))
    query = _on_sale().where(Product.stock > 0).order_by(Product.sales.desc()).limit(limit)
    if exclude_id is not None:
        query = query.where(Product.id != exclude_id)
    return assembler.cards_of(db, list(db.scalars(query)))


def _to_decimal(text: str) -> Decimal:
    try:
        return Decimal(text.strip())
    except (InvalidOperation, ValueError):
        raise BizError("价格区间不合法") from None
