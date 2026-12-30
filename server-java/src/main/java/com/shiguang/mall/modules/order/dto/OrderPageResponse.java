package com.shiguang.mall.modules.order.dto;

import lombok.Data;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 订单列表响应：分页 + 各状态计数（给页签用） */
@Data
public class OrderPageResponse {

    private List<OrderVO> list;
    private long total;
    private long page;
    private long size;
    private long pages;
    private Map<String, Long> counts = new LinkedHashMap<>();
    private List<String> statuses = new java.util.ArrayList<>();
}
