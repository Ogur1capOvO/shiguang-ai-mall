package com.shiguang.mall.modules.product.dto;

import lombok.Data;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

/**
 * 商品详情页响应：详情 + 猜你喜欢
 */
@Data
public class ProductDetailResponse {

    private ProductVO product;
    private List<ProductCardVO> recommend = new ArrayList<>();
}
