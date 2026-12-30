"""购物车入参模型。"""

from pydantic import Field

from app.core.schemas import CamelModel


class CartAddRequest(CamelModel):
    """加入购物车：给 skuId，或给 spec 由后端匹配 SKU。"""

    product_id: int
    sku_id: int | None = None
    spec: dict[str, str] | None = None
    spec_key: str | None = None
    qty: int = Field(default=1, ge=1)


class CartUpdateRequest(CamelModel):
    """修改数量 / 勾选状态。"""

    qty: int | None = None
    checked: bool | None = None


class CartMergeRequest(CamelModel):
    """合并本地购物车（未登录时加购，登录后同步）。"""

    items: list[CartAddRequest] = Field(default_factory=list)
