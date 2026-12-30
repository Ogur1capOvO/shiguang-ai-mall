package com.shiguang.mall.modules.product.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("sp_product")
public class Product {

    @TableId(type = IdType.AUTO)
    private Long id;

    private String sku;

    private String name;

    private String subtitle;

    private String brand;

    @TableField("category_id")
    private Long categoryId;

    private BigDecimal price;

    @TableField("market_price")
    private BigDecimal marketPrice;

    /** 总库存 = 各 SKU 库存之和 */
    private Integer stock;

    private Integer sales;

    @TableField("off_shelf")
    private Boolean offShelf;

    /** 逗号分隔：热卖,新品 */
    private String tags;

    /** 逗号分隔：正品保障,包邮 */
    private String services;

    private String description;

    @TableField("created_at")
    private LocalDateTime createdAt;

    @TableField("updated_at")
    private LocalDateTime updatedAt;
}
