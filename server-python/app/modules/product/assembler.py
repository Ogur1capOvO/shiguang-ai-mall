"""商品详情组装：图集 / 规格 / SKU / 分类名统一在这里拼接，商城与后台共用。"""

from collections.abc import Iterable, Sequence
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.catalog import Category, Product, ProductImage, ProductSpec, Sku
from app.support.product_status import product_status


def split_csv(raw: str | None) -> list[str]:
    """逗号分隔字符串 → 去空去重列表。"""
    if not raw or not raw.strip():
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def join_csv(values: Iterable[str] | None) -> str | None:
    """列表 → 逗号分隔字符串，全空返回 None。"""
    if not values:
        return None
    joined = ",".join(v.strip() for v in values if v and v.strip())
    return joined or None


def cover_map(db: Session, product_ids: Sequence[int]) -> dict[int, str]:
    """批量取封面，避免列表 N+1。"""
    if not product_ids:
        return {}
    stmt = (
        select(ProductImage)
        .where(ProductImage.product_id.in_(list(product_ids)))
        .order_by(ProductImage.sort_no.asc(), ProductImage.id.asc())
    )
    result: dict[int, str] = {}
    for image in db.scalars(stmt):
        result.setdefault(image.product_id, image.url)
    return result


def cover(db: Session, product_id: int) -> str | None:
    """单商品封面。"""
    return cover_map(db, [product_id]).get(product_id)


def images(db: Session, product_id: int) -> list[str]:
    """商品图集（按 sort_no）。"""
    stmt = (
        select(ProductImage)
        .where(ProductImage.product_id == product_id)
        .order_by(ProductImage.sort_no.asc(), ProductImage.id.asc())
    )
    return [img.url for img in db.scalars(stmt)]


def specs(db: Session, product_id: int) -> list[dict[str, Any]]:
    """规格属性列表，values 为 [{label, delta}]。"""
    stmt = (
        select(ProductSpec)
        .where(ProductSpec.product_id == product_id)
        .order_by(ProductSpec.sort_no.asc(), ProductSpec.id.asc())
    )
    return [
        {"name": spec.name, "values": read_spec_values(spec.values_json)}
        for spec in db.scalars(stmt)
    ]


def skus(db: Session, product_id: int) -> list[dict[str, Any]]:
    """SKU 列表，spec 由 spec_key 反解。"""
    stmt = select(Sku).where(Sku.product_id == product_id).order_by(Sku.id.asc())
    return [
        {
            "spec": parse_spec_key(sku.spec_key),
            "price": sku.price,
            "stock": sku.stock,
            "enabled": bool(sku.enabled),
        }
        for sku in db.scalars(stmt)
    ]


def read_spec_values(raw: Any) -> list[dict[str, Any]]:
    """容错读取 JSON 规格值，格式异常按空列表处理。"""
    if not isinstance(raw, list):
        return []
    result: list[dict[str, Any]] = []
    for item in raw:
        if isinstance(item, dict) and "label" in item:
            result.append({"label": str(item["label"]), "delta": int(item.get("delta") or 0)})
    return result


def parse_spec_key(spec_key: str | None) -> dict[str, str]:
    """颜色=雾黑;版本=标准版 → {"颜色": "雾黑", "版本": "标准版"}。"""
    result: dict[str, str] = {}
    if not spec_key or not spec_key.strip() or spec_key == "默认":
        return result
    for part in spec_key.split(";"):
        index = part.find("=")
        if index > 0:
            result[part[:index]] = part[index + 1 :]
    return result


def build_spec_key(spec: dict[str, str] | None) -> str:
    """{"版本": "标准版", "颜色": "雾黑"} → 颜色=雾黑;版本=标准版（按 key 排序保证唯一）。"""
    if not spec:
        return "默认"
    return ";".join(f"{key}={value}" for key, value in sorted(spec.items()))


def format_spec(db: Session, product_id: int, spec_key: str | None) -> str:
    """按商品自身规格顺序格式化，避免暴露内部 key 顺序。"""
    mapping = parse_spec_key(spec_key)
    if not mapping:
        return "默认规格"
    ordered = [item["name"] for item in specs(db, product_id)]
    parts = [f"{name}：{mapping[name]}" for name in ordered if name in mapping]
    parts.extend(f"{key}：{value}" for key, value in mapping.items() if key not in ordered)
    return " / ".join(parts) if parts else (spec_key or "默认规格")


def product_card(entity: Product, image: str | None) -> dict[str, Any]:
    """商城列表 / 推荐用的精简商品卡。"""
    return {
        "id": entity.id,
        "name": entity.name,
        "cover": image,
        "price": entity.price,
        "marketPrice": entity.market_price,
        "sales": entity.sales or 0,
        "stock": entity.stock or 0,
        "tags": split_csv(entity.tags),
    }


def cards_of(db: Session, products: Sequence[Product]) -> list[dict[str, Any]]:
    """批量组装商品卡。"""
    if not products:
        return []
    covers = cover_map(db, [p.id for p in products])
    return [product_card(p, covers.get(p.id)) for p in products]


def product_vo(db: Session, entity: Product) -> dict[str, Any]:
    """完整商品出参（后台 + 商城详情共用）。"""
    category = db.get(Category, entity.category_id)
    gallery = images(db, entity.id)
    stock = entity.stock or 0
    off_shelf = bool(entity.off_shelf)
    return {
        "id": entity.id,
        "sku": entity.sku,
        "name": entity.name,
        "subtitle": entity.subtitle,
        "brand": entity.brand,
        "categoryId": entity.category_id,
        "categoryName": category.name if category else "",
        "price": entity.price,
        "marketPrice": entity.market_price,
        "stock": stock,
        "sales": entity.sales or 0,
        "offShelf": off_shelf,
        "status": product_status(off_shelf, stock),
        "tags": split_csv(entity.tags),
        "services": split_csv(entity.services),
        "description": entity.description,
        "cover": gallery[0] if gallery else None,
        "images": gallery,
        "specs": specs(db, entity.id),
        "skus": skus(db, entity.id),
        "createdAt": entity.created_at,
    }
