package com.shiguang.mall.modules.coupon.service;

import com.shiguang.mall.modules.coupon.dto.CouponCreateRequest;
import com.shiguang.mall.modules.coupon.dto.CouponVO;

import java.math.BigDecimal;
import java.util.List;

public interface CouponService {

    /** 商城可见：进行中的券（购物车/结算展示） */
    List<CouponVO> listActive();

    /** 后台：全部券 */
    List<CouponVO> listAll();

    CouponVO create(CouponCreateRequest request);

    CouponVO toggleStatus(Long id);

    /** 按订单金额匹配最优券（优先级：指定券 → 门槛够的最大优惠） */
    CouponVO bestFor(BigDecimal amount, Long preferredId);

    /** 核销 +1 */
    void markUsed(Long id);
}
