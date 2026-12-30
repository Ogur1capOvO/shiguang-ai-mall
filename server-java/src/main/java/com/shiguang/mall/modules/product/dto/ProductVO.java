package com.shiguang.mall.modules.product.dto;

import com.shiguang.mall.modules.product.entity.Product;
import com.shiguang.mall.modules.product.support.ProductStatus;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * 商品出参（后台完整信息 + 商城展示所需字段）
 */
@Data
public class ProductVO {

    private Long id;
    private String sku;
    private String name;
    private String subtitle;
    private String brand;
    private Long categoryId;
    private String categoryName;
    private BigDecimal price;
    private BigDecimal marketPrice;
    private Integer stock;
    private Integer sales;
    private Boolean offShelf;
    /** 状态标签：{ key: green|amber|red|gray, text: 在售/低库存/缺货/已下架 } */
    private StatusInfo status;
    private List<String> tags = new ArrayList<>();
    private List<String> services = new ArrayList<>();
    private String description;
    private String cover;
    private List<String> images = new ArrayList<>();
    private List<SpecDTO> specs = new ArrayList<>();
    private List<SkuDTO> skus = new ArrayList<>();
    private LocalDateTime createdAt;

    @Data
    public static class StatusInfo {
        private String key;
        private String text;

        public static StatusInfo of(ProductStatus status) {
            StatusInfo info = new StatusInfo();
            info.key = status.key();
            info.text = status.text();
            return info;
        }
    }

    /** 基础字段（不含图集/规格/SKU），其余由 service 填充 */
    public static ProductVO of(Product entity) {
        ProductVO vo = new ProductVO();
        vo.id = entity.getId();
        vo.sku = entity.getSku();
        vo.name = entity.getName();
        vo.subtitle = entity.getSubtitle();
        vo.brand = entity.getBrand();
        vo.categoryId = entity.getCategoryId();
        vo.price = entity.getPrice();
        vo.marketPrice = entity.getMarketPrice();
        vo.stock = entity.getStock() == null ? 0 : entity.getStock();
        vo.sales = entity.getSales() == null ? 0 : entity.getSales();
        vo.offShelf = Boolean.TRUE.equals(entity.getOffShelf());
        vo.status = StatusInfo.of(ProductStatus.of(vo.offShelf, vo.stock));
        vo.tags = split(entity.getTags());
        vo.services = split(entity.getServices());
        vo.description = entity.getDescription();
        vo.createdAt = entity.getCreatedAt();
        return vo;
    }

    private static List<String> split(String csv) {
        if (csv == null || csv.isBlank()) {
            return new ArrayList<>();
        }
        return Arrays.stream(csv.split(",")).map(String::trim).filter(s -> !s.isEmpty()).toList();
    }
}
