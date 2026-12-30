package com.shiguang.mall.modules.product.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

/**
 * 商品规格属性：颜色 / 版本 + 可选值（JSON）
 */
@Data
@TableName("sp_product_spec")
public class ProductSpec {

    @TableId(type = IdType.AUTO)
    private Long id;

    private Long productId;

    private String name;

    /** [{"label":"雾黑","delta":0}] */
    @TableField("values_json")
    private String valuesJson;

    private Integer sortNo;
}
