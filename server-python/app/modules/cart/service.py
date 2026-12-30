"""购物车业务逻辑。"""

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.db.models.cart import CartItem
from app.db.models.catalog import Product, Sku
from app.modules.cart.schemas import CartAddRequest, CartMergeRequest
from app.modules.product import assembler

MAX_QTY = 99


def list_items(db: Session, account_id: int) -> list[dict[str, Any]]:
    """当前账号的购物车（按加入时间倒序）。"""
    rows = list(
        db.scalars(
            select(CartItem).where(CartItem.account_id == account_id).order_by(CartItem.id.desc())
        )
    )
    if not rows:
        return []
    products = _products(db, [row.product_id for row in rows])
    skus = _skus(db, [row.sku_id for row in rows])
    covers = assembler.cover_map(db, list(products.keys()))
    return [
        _to_vo(
            db,
            row,
            products.get(row.product_id),
            skus.get(row.sku_id),
            covers.get(row.product_id),
        )
        for row in rows
    ]


def add(db: Session, account_id: int, request: CartAddRequest) -> dict[str, Any]:
    """加购：同 SKU 累加数量，上限 99。"""
    product = db.get(Product, request.product_id)
    if product is None or product.off_shelf:
        raise BizError("商品不存在或已下架")
    sku = _resolve_sku(db, request)
    if sku is None:
        raise BizError("该规格暂不可售")
    qty = request.qty if request.qty and request.qty >= 1 else 1

    exist = db.scalar(
        select(CartItem)
        .where(CartItem.account_id == account_id, CartItem.sku_id == sku.id)
        .limit(1)
    )
    if exist is not None:
        exist.qty = min(MAX_QTY, (exist.qty or 0) + qty)
        exist.checked = True
        exist.updated_at = datetime.now()
        db.commit()
        return _to_vo(db, exist, product, sku, assembler.cover(db, product.id))

    row = CartItem(
        account_id=account_id,
        product_id=product.id,
        sku_id=sku.id,
        spec_key=sku.spec_key,
        qty=min(MAX_QTY, qty),
        checked=True,
    )
    db.add(row)
    db.commit()
    return _to_vo(db, row, product, sku, assembler.cover(db, product.id))


def update(
    db: Session, account_id: int, item_id: int, qty: int | None, checked: bool | None
) -> dict[str, Any]:
    """修改数量 / 勾选；失效行不允许勾选。"""
    row = _require_own(db, account_id, item_id)
    if qty is not None:
        row.qty = max(1, min(MAX_QTY, qty))
    if checked is not None and not _invalid(db, row):
        row.checked = checked
    row.updated_at = datetime.now()
    db.commit()

    product = db.get(Product, row.product_id)
    sku = db.get(Sku, row.sku_id)
    cover = assembler.cover(db, product.id) if product else None
    return _to_vo(db, row, product, sku, cover)


def remove(db: Session, account_id: int, item_id: int) -> None:
    """删除购物车行。"""
    row = _require_own(db, account_id, item_id)
    db.delete(row)
    db.commit()


def remove_checked(db: Session, account_id: int) -> int:
    """删除已勾选的（跳过失效行）。"""
    rows = list(
        db.scalars(
            select(CartItem).where(CartItem.account_id == account_id, CartItem.checked.is_(True))
        )
    )
    count = 0
    for row in rows:
        if not _invalid(db, row):
            db.delete(row)
            count += 1
    db.commit()
    return count


def check_all(db: Session, account_id: int, checked: bool) -> int:
    """全选 / 全不选（跳过失效行）。"""
    rows = list(db.scalars(select(CartItem).where(CartItem.account_id == account_id)))
    count = 0
    for row in rows:
        if _invalid(db, row):
            continue
        row.checked = checked
        row.updated_at = datetime.now()
        count += 1
    db.commit()
    return count


def merge(db: Session, account_id: int, request: CartMergeRequest) -> int:
    """合并本地购物车，失效商品静默跳过。"""
    count = 0
    for item in request.items:
        try:
            add(db, account_id, item)
            count += 1
        except BizError:
            continue
    return count


def _require_own(db: Session, account_id: int, item_id: int) -> CartItem:
    row = db.get(CartItem, item_id)
    if row is None or row.account_id != account_id:
        raise BizError("购物车商品不存在", 404)
    return row


def _resolve_sku(db: Session, request: CartAddRequest) -> Sku | None:
    """按 skuId 或规格组合定位可用 SKU，找不到时退回第一个可用 SKU。"""
    if request.sku_id is not None:
        sku = db.get(Sku, request.sku_id)
        return None if sku is None or not sku.enabled else sku

    skus = list(
        db.scalars(
            select(Sku)
            .where(Sku.product_id == request.product_id, Sku.enabled.is_(True))
            .order_by(Sku.id.asc())
        )
    )
    if not skus:
        return None
    key = request.spec_key
    if not key and request.spec:
        key = assembler.build_spec_key(request.spec)
    if not key:
        return skus[0]
    return next((sku for sku in skus if sku.spec_key == key), skus[0])


def _invalid(db: Session, row: CartItem) -> bool:
    """商品下架 / SKU 失效 / 无库存 → 行失效。"""
    product = db.get(Product, row.product_id)
    sku = db.get(Sku, row.sku_id)
    if product is None or product.off_shelf:
        return True
    return sku is None or not sku.enabled or not sku.stock or sku.stock <= 0


def _to_vo(
    db: Session, row: CartItem, product: Product | None, sku: Sku | None, cover: str | None
) -> dict[str, Any]:
    """购物车行出参，带失效标记与可售库存。"""
    vo: dict[str, Any] = {
        "id": row.id,
        "productId": row.product_id,
        "skuId": row.sku_id,
        "name": product.name if product else None,
        "spec": None,
        "cover": cover if product else None,
        "price": None,
        "marketPrice": product.market_price if product else None,
        "qty": row.qty,
        "checked": bool(row.checked),
        "invalid": False,
        "stock": None,
    }
    if sku is not None:
        vo["price"] = sku.price
        vo["stock"] = sku.stock
        vo["spec"] = assembler.format_spec(db, row.product_id, sku.spec_key)
    else:
        vo["spec"] = assembler.format_spec(db, row.product_id, row.spec_key)
        vo["price"] = product.price if product else None

    vo["invalid"] = (
        product is None
        or bool(product.off_shelf)
        or sku is None
        or not sku.enabled
        or not sku.stock
        or sku.stock <= 0
    )
    return vo


def _products(db: Session, ids: list[int]) -> dict[int, Product]:
    unique = list({pid for pid in ids})
    return {p.id: p for p in db.scalars(select(Product).where(Product.id.in_(unique)))}


def _skus(db: Session, ids: list[int]) -> dict[int, Sku]:
    unique = list({sid for sid in ids})
    return {s.id: s for s in db.scalars(select(Sku).where(Sku.id.in_(unique)))}
