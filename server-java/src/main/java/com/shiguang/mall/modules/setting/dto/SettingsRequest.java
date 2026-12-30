package com.shiguang.mall.modules.setting.dto;

import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import lombok.Data;

import java.math.BigDecimal;

/** 保存店铺设置入参 */
@Data
public class SettingsRequest {

    @NotBlank(message = "店铺名称不能为空")
    private String name;

    private String slogan;

    private String servicePhone;

    private String workTime;

    @DecimalMin(value = "0", message = "包邮门槛不能为负数")
    private BigDecimal freeShipThreshold;

    @DecimalMin(value = "0", message = "运费不能为负数")
    private BigDecimal shippingFee;

    private Integer noReasonDays;

    private Integer autoConfirmDays;

    private Integer stockWarn;

    private Boolean allowGuestCart;

    private Boolean invoice;

    private String remark;
}
