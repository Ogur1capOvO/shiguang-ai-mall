package com.shiguang.mall.modules.order.dto;

import lombok.Data;

/** 提交订单：下单购物车里「已勾选」的商品，可选一张优惠券 */
@Data
public class CreateOrderRequest {

    private Long couponId;

    private String receiverName;

    private String receiverPhone;

    private String address;

    private String remark;
}
