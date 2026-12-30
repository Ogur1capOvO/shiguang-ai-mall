package com.shiguang.mall.modules.cart.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("sp_cart_item")
public class CartItem {

    @TableId(type = IdType.AUTO)
    private Long id;

    private Long accountId;

    private Long productId;

    private Long skuId;

    /** 颜色=雾黑;版本=标准版 */
    private String specKey;

    private Integer qty;

    private Boolean checked;

    @TableField("created_at")
    private LocalDateTime createdAt;

    private LocalDateTime updatedAt;
}
