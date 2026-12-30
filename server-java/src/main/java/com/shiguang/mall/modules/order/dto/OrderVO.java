package com.shiguang.mall.modules.order.dto;

import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

/** 订单出参（买家端/管理端共用） */
@Data
public class OrderVO {

    private Long id;
    private String orderNo;
    private String status;
    private BigDecimal itemsAmount;
    private BigDecimal discount;
    private BigDecimal amount;
    private String buyerName;
    private String buyerPhone;
    private String address;
    private String remark;
    private LocalDateTime createdAt;
    private LocalDateTime paidAt;
    private LocalDateTime shippedAt;
    private LocalDateTime finishedAt;
    private LocalDateTime canceledAt;
    private List<OrderItemVO> items = new ArrayList<>();
}
