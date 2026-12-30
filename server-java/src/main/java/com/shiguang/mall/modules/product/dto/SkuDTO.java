package com.shiguang.mall.modules.product.dto;

import lombok.Data;

import java.math.BigDecimal;
import java.util.Map;

/** SKU 出入参：规格组合 + 价格 + 库存 */
@Data
public class SkuDTO {
    /** {"颜色":"雾黑","版本":"标准版"} */
    private Map<String, String> spec;
    private BigDecimal price;
    private Integer stock;
    private Boolean enabled;
}
