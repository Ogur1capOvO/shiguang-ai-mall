"""商品入参模型。"""

from decimal import Decimal

from pydantic import Field

from app.core.schemas import CamelModel


class SpecValueIn(CamelModel):
    """规格可选值：label + 相对基础价的加价。"""

    label: str
    delta: int = 0


class SpecIn(CamelModel):
    """规格属性：颜色 / 版本。"""

    name: str
    values: list[SpecValueIn] = Field(default_factory=list)


class SkuIn(CamelModel):
    """SKU 出入参：规格组合 + 价格 + 库存。"""

    spec: dict[str, str] = Field(default_factory=dict)
    price: Decimal | None = None
    stock: int | None = None
    enabled: bool | None = None


class ProductRequest(CamelModel):
    """商品新增 / 编辑入参：传了 skus 以 skus 为准，否则按 stock 生成默认 SKU。"""

    sku: str | None = Field(default=None, max_length=64)
    name: str = Field(min_length=1, max_length=128)
    subtitle: str | None = Field(default=None, max_length=255)
    brand: str | None = Field(default=None, max_length=64)
    category_id: int
    price: Decimal = Field(gt=0)
    market_price: Decimal | None = None
    stock: int | None = Field(default=None, ge=0)
    off_shelf: bool | None = None
    tags: list[str] | None = None
    services: list[str] | None = None
    description: str | None = None
    images: list[str] | None = None
    specs: list[SpecIn] | None = None
    skus: list[SkuIn] | None = None


class BatchShelfRequest(CamelModel):
    """批量上下架入参。"""

    ids: list[int] = Field(default_factory=list)
    off_shelf: bool = False


class BatchDeleteRequest(CamelModel):
    """批量删除入参。"""

    ids: list[int] = Field(default_factory=list)
