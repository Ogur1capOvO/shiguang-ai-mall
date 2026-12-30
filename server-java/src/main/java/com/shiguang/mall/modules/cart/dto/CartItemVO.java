package com.shiguang.mall.modules.cart.dto;

import lombok.Data;

import java.math.BigDecimal;

/** 购物车行（含商品快照与失效标记） */
@Data
public class CartItemVO {

    private Long id;
    private Long productId;
    private Long skuId;
    private String name;
    private String spec;
    private String cover;
    private BigDecimal price;
    private BigDecimal marketPrice;
    private Integer qty;
    private Boolean checked;
    /** 商品下架 / 库存不足 / SKU 失效 → true，前端置灰不可选 */
    private Boolean invalid;
    /** 当前可售库存（按 SKU） */
    private Integer stock;
}
