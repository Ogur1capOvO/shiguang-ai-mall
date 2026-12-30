package com.shiguang.mall.modules.product.support;

/**
 * 商品状态派生规则（后端与前端展示保持一致）
 *   已下架 → 缺货 → 低库存(<100) → 在售
 */
public record ProductStatus(String key, String text) {

    public static ProductStatus of(boolean offShelf, int stock) {
        if (offShelf) {
            return new ProductStatus("gray", "已下架");
        }
        if (stock <= 0) {
            return new ProductStatus("red", "缺货");
        }
        if (stock < 100) {
            return new ProductStatus("amber", "低库存");
        }
        return new ProductStatus("green", "在售");
    }
}
