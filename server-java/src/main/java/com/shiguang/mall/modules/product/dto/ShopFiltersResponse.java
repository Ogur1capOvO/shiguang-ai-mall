package com.shiguang.mall.modules.product.dto;

import lombok.Data;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * 列表页筛选选项
 */
@Data
public class ShopFiltersResponse {

    private List<Map<String, Object>> categories = new ArrayList<>();
    private List<String> brands = new ArrayList<>();
    private List<String> services = new ArrayList<>();
    private List<Map<String, String>> priceRanges = new ArrayList<>();
}
