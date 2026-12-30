"""分类模块：入参模型与出参组装。"""

from pydantic import Field

from app.core.schemas import CamelModel
from app.db.models.catalog import Category


class CategoryRequest(CamelModel):
    """分类新增 / 编辑入参。"""

    name: str = Field(min_length=1, max_length=64)
    icon_text: str | None = Field(default=None, max_length=8)
    color: str | None = None
    enabled: bool | None = None


def category_vo(category: Category, product_count: int) -> dict:
    """分类出参（含该分类下的商品数）。"""
    return {
        "id": category.id,
        "name": category.name,
        "iconText": category.icon_text,
        "color": category.color,
        "sortNo": category.sort_no,
        "enabled": bool(category.enabled),
        "productCount": product_count,
    }
