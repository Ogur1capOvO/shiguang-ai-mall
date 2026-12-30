package com.shiguang.mall.modules.coupon.dto;

import jakarta.validation.constraints.DecimalMin;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDate;

/** 新建优惠券 */
@Data
public class CouponCreateRequest {

    private BigDecimal threshold = BigDecimal.ZERO;

    @DecimalMin(value = "0.01", message = "请填写有效的优惠金额")
    private BigDecimal minus;

    private LocalDate startAt;

    private LocalDate endAt;
}
