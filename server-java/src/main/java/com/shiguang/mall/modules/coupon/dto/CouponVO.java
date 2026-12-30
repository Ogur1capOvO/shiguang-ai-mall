package com.shiguang.mall.modules.coupon.dto;

import com.shiguang.mall.modules.coupon.entity.Coupon;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDate;

@Data
public class CouponVO {

    private Long id;
    private String label;
    private BigDecimal threshold;
    private BigDecimal minus;
    private String status;
    private LocalDate startAt;
    private LocalDate endAt;
    private Integer claimed;
    private Integer used;

    public static CouponVO of(Coupon c) {
        CouponVO vo = new CouponVO();
        vo.id = c.getId();
        vo.label = c.getLabel();
        vo.threshold = c.getThreshold();
        vo.minus = c.getMinus();
        vo.status = c.getStatus();
        vo.startAt = c.getStartAt();
        vo.endAt = c.getEndAt();
        vo.claimed = c.getClaimed();
        vo.used = c.getUsed();
        return vo;
    }
}
