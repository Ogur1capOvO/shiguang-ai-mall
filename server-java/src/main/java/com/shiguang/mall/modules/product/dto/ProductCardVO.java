package com.shiguang.mall.modules.product.dto;

import com.shiguang.mall.modules.product.entity.Product;
import lombok.Data;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * 商城列表 / 推荐用的精简商品卡
 */
@Data
public class ProductCardVO {

    private Long id;
    private String name;
    private String cover;
    private BigDecimal price;
    private BigDecimal marketPrice;
    private Integer sales;
    private Integer stock;
    private List<String> tags = new ArrayList<>();

    public static ProductCardVO of(Product entity, String cover) {
        ProductCardVO vo = new ProductCardVO();
        vo.id = entity.getId();
        vo.name = entity.getName();
        vo.cover = cover;
        vo.price = entity.getPrice();
        vo.marketPrice = entity.getMarketPrice();
        vo.sales = entity.getSales() == null ? 0 : entity.getSales();
        vo.stock = entity.getStock() == null ? 0 : entity.getStock();
        vo.tags = entity.getTags() == null || entity.getTags().isBlank()
                ? new ArrayList<>()
                : Arrays.stream(entity.getTags().split(",")).map(String::trim).filter(s -> !s.isEmpty()).toList();
        return vo;
    }
}
