package com.shiguang.mall.modules.order.dto;

import lombok.Data;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/** 个人中心：账号信息 + 订单状态计数 + 最近订单 */
@Data
public class ProfileResponse {

    private Map<String, Object> user = new LinkedHashMap<>();
    private Map<String, Long> counts = new LinkedHashMap<>();
    private List<OrderVO> orders = new ArrayList<>();
}
