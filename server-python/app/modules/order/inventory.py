"""库存原子操作：条件更新 + 表达式增减，避免并发超卖与丢失更新。"""

from sqlalchemy import func, update
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.db.models.catalog import Product, Sku

NO_SESSION_SYNC = {"synchronize_session": False}


def deduct(db: Session, *, product_id: int, sku_id: int | None, qty: int, name: str) -> None:
    """扣减 SKU 与商品汇总库存并累加销量，任一不足即抛业务异常。

    判定与扣减在同一条 UPDATE 中完成（`stock >= qty` 作为条件），影响行数为 0
    说明并发下库存已被抢走，直接失败，不会出现超卖或负库存。
    """
    if qty <= 0:
        raise BizError("购买数量必须大于 0")

    if sku_id is not None:
        sku_changed = db.execute(
            update(Sku).where(Sku.id == sku_id, Sku.stock >= qty).values(stock=Sku.stock - qty),
            execution_options=NO_SESSION_SYNC,
        ).rowcount
        if not sku_changed:
            raise BizError(f"「{name}」库存不足，请刷新后重试")

    product_changed = db.execute(
        update(Product)
        .where(Product.id == product_id, Product.stock >= qty)
        .values(stock=Product.stock - qty, sales=Product.sales + qty),
        execution_options=NO_SESSION_SYNC,
    ).rowcount
    if not product_changed:
        raise BizError(f"「{name}」库存不足，请刷新后重试")


def restore(db: Session, *, product_id: int, sku_id: int | None, qty: int) -> None:
    """退回库存并回滚销量（销量以 0 兜底，不会减成负数）。"""
    if qty <= 0:
        return
    if sku_id is not None:
        db.execute(
            update(Sku).where(Sku.id == sku_id).values(stock=Sku.stock + qty),
            execution_options=NO_SESSION_SYNC,
        )
    db.execute(
        update(Product)
        .where(Product.id == product_id)
        .values(stock=Product.stock + qty, sales=func.greatest(Product.sales - qty, 0)),
        execution_options=NO_SESSION_SYNC,
    )
