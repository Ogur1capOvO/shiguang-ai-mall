package com.shiguang.mall.modules.cart.dto;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import lombok.Data;

import java.util.Map;

/** 加入购物车：给 skuId，或给 spec 由后端匹配 SKU */
@Data
public class CartAddRequest {

    @NotNull(message = "请选择商品")
    private Long productId;

    private Long skuId;

    /** {"颜色":"雾黑","版本":"标准版"} */
    private Map<String, String> spec;

    private String specKey;

    @Min(value = 1, message = "数量至少 1 件")
    private Integer qty = 1;
}
