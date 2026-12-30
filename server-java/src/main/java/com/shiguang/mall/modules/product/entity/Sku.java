package com.shiguang.mall.modules.product.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;

/**
 * SKU：规格组合 + 独立价格与库存
 */
@Data
@TableName("sp_sku")
public class Sku {

    @TableId(type = IdType.AUTO)
    private Long id;

    private Long productId;

    /** 颜色=雾黑;版本=标准版 */
    private String specKey;

    private BigDecimal price;

    private Integer stock;

    private Boolean enabled;
}
