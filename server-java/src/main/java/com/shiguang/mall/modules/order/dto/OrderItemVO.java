package com.shiguang.mall.modules.order.dto;

import lombok.Data;

import java.math.BigDecimal;

/** 订单明细出参 */
@Data
public class OrderItemVO {

    private Long productId;
    private Long skuId;
    private String name;
    private String spec;
    private String cover;
    private BigDecimal price;
    private BigDecimal marketPrice;
    private Integer qty;
}
