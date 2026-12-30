"""分类业务逻辑（管理员维护 + 商城只读）。"""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.db.models.catalog import Category, Product
from app.modules.category.schemas import CategoryRequest, category_vo


def _list_by_enabled(db: Session, enabled_only: bool) -> list[dict]:
    stmt = select(Category).order_by(Category.sort_no.asc(), Category.id.asc())
    if enabled_only:
        stmt = stmt.where(Category.enabled.is_(True))
    categories = list(db.scalars(stmt))
    counts = _count_by_category(db)
    return [category_vo(c, counts.get(c.id, 0)) for c in categories]


def list_all(db: Session) -> list[dict]:
    """全部分类（后台）。"""
    return _list_by_enabled(db, False)


def list_enabled(db: Session) -> list[dict]:
    """启用中的分类（商城）。"""
    return _list_by_enabled(db, True)


def create(db: Session, request: CategoryRequest) -> dict:
    """新建分类，名称唯一，排序号自动追加到末尾。"""
    name = request.name.strip()
    if _exists_name(db, name):
        raise BizError("该分类名称已存在", 409)
    entity = Category(
        name=name,
        icon_text=(request.icon_text or name)[:1],
        color=request.color or "c1",
        sort_no=_next_sort_no(db),
        enabled=True if request.enabled is None else request.enabled,
    )
    db.add(entity)
    db.flush()
    db.commit()
    return category_vo(entity, 0)


def update(db: Session, category_id: int, request: CategoryRequest) -> dict:
    """编辑分类；未传的字段保持原值。"""
    entity = require(db, category_id)
    name = request.name.strip()
    if name != entity.name and _exists_name(db, name):
        raise BizError("该分类名称已存在", 409)
    entity.name = name
    if request.icon_text:
        entity.icon_text = request.icon_text[:1]
    if request.color:
        entity.color = request.color
    if request.enabled is not None:
        entity.enabled = request.enabled
    entity.updated_at = datetime.now()
    db.commit()
    return category_vo(entity, _count_products(db, category_id))


def move(db: Session, category_id: int, direction: int) -> None:
    """上移 / 下移：与相邻分类交换排序号。"""
    categories = list(
        db.scalars(select(Category).order_by(Category.sort_no.asc(), Category.id.asc()))
    )
    index = next((i for i, c in enumerate(categories) if c.id == category_id), -1)
    if index < 0:
        raise BizError("分类不存在", 404)
    target = index + (-1 if direction < 0 else 1)
    if target < 0 or target >= len(categories):
        raise BizError("已经到头了")
    current, neighbor = categories[index], categories[target]
    current.sort_no, neighbor.sort_no = neighbor.sort_no, current.sort_no
    db.commit()


def delete(db: Session, category_id: int) -> None:
    """删除分类；分类下仍有商品时拒绝。"""
    entity = require(db, category_id)
    count = _count_products(db, category_id)
    if count > 0:
        raise BizError(f"「{entity.name}」下还有 {count} 件商品，先移走再删除")
    db.delete(entity)
    db.commit()


def require(db: Session, category_id: int) -> Category:
    """按 id 取分类，不存在抛 404。"""
    entity = db.get(Category, category_id)
    if entity is None:
        raise BizError("分类不存在", 404)
    return entity


def require_exists(db: Session, category_id: int) -> None:
    """供商品模块校验分类有效性。"""
    require(db, category_id)


def _exists_name(db: Session, name: str) -> bool:
    return db.scalar(select(func.count()).select_from(Category).where(Category.name == name)) > 0


def _count_products(db: Session, category_id: int) -> int:
    return int(
        db.scalar(
            select(func.count()).select_from(Product).where(Product.category_id == category_id)
        )
        or 0
    )


def _count_by_category(db: Session) -> dict[int, int]:
    """一次 group by 拿到每个分类的商品数，避免 N+1。"""
    rows: Sequence = db.execute(
        select(Product.category_id, func.count()).group_by(Product.category_id)
    ).all()
    return {int(cid): int(cnt) for cid, cnt in rows if cid is not None}


def _next_sort_no(db: Session) -> int:
    max_sort = db.scalar(select(func.max(Category.sort_no))) or 0
    return int(max_sort) + 1
