"""商品状态派生规则（与前端展示保持一致）：已下架 → 缺货 → 低库存(<100) → 在售。"""

LOW_STOCK_LINE = 100


def product_status(off_shelf: bool, stock: int) -> dict[str, str]:
    """返回状态标签 {key, text}。"""
    if off_shelf:
        return {"key": "gray", "text": "已下架"}
    if stock <= 0:
        return {"key": "red", "text": "缺货"}
    if stock < LOW_STOCK_LINE:
        return {"key": "amber", "text": "低库存"}
    return {"key": "green", "text": "在售"}
