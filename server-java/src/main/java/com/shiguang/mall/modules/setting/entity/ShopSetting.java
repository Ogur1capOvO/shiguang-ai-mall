package com.shiguang.mall.modules.setting.entity;

import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

/**
 * 店铺设置（单行表，id 固定 1）
 */
@Data
@TableName("sp_shop_setting")
public class ShopSetting {

    @TableId
    private Long id;

    private String name;

    private String slogan;

    private String servicePhone;

    private String workTime;

    private BigDecimal freeShipThreshold;

    private BigDecimal shippingFee;

    private Integer noReasonDays;

    private Integer autoConfirmDays;

    private Integer stockWarn;

    private Boolean allowGuestCart;

    private Boolean invoice;

    private String remark;

    @TableField("updated_at")
    private LocalDateTime updatedAt;
}
