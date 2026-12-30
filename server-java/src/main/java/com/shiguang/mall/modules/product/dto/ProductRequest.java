package com.shiguang.mall.modules.product.dto;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import lombok.Data;

import java.math.BigDecimal;
import java.util.List;

/**
 * 商品新增/编辑入参
 * 传了 skus 就以 skus 为准（价格取最低价、库存取汇总）；不传则按 specs 自动生成
 */
@Data
public class ProductRequest {

    @Size(max = 64, message = "SKU 编码过长")
    private String sku;

    @NotBlank(message = "请填写商品名称")
    @Size(max = 128, message = "商品名称过长")
    private String name;

    @Size(max = 255, message = "副标题过长")
    private String subtitle;

    @Size(max = 64, message = "品牌过长")
    private String brand;

    @NotNull(message = "请选择商品分类")
    private Long categoryId;

    @NotNull(message = "请填写售价")
    @DecimalMin(value = "0.01", message = "售价必须大于 0")
    private BigDecimal price;

    private BigDecimal marketPrice;

    @Min(value = 0, message = "库存必须是非负数字")
    private Integer stock;

    private Boolean offShelf;

    private List<String> tags;

    private List<String> services;

    private String description;

    /** 图集，按顺序，第 1 张为主图 */
    private List<String> images;

    private List<SpecDTO> specs;

    private List<SkuDTO> skus;
}
