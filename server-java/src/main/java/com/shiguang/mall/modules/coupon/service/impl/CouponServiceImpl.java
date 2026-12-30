package com.shiguang.mall.modules.coupon.service.impl;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.shiguang.mall.common.BizException;
import com.shiguang.mall.modules.coupon.dto.CouponCreateRequest;
import com.shiguang.mall.modules.coupon.dto.CouponVO;
import com.shiguang.mall.modules.coupon.entity.Coupon;
import com.shiguang.mall.modules.coupon.mapper.CouponMapper;
import com.shiguang.mall.modules.coupon.service.CouponService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.util.Comparator;
import java.util.List;

@Service
@RequiredArgsConstructor
public class CouponServiceImpl implements CouponService {

    private static final String ACTIVE = "进行中";
    private static final String DISABLED = "已停用";

    private final CouponMapper couponMapper;

    @Override
    public List<CouponVO> listActive() {
        return couponMapper.selectList(Wrappers.<Coupon>lambdaQuery()
                        .eq(Coupon::getStatus, ACTIVE)
                        .orderByAsc(Coupon::getThreshold))
                .stream().map(CouponVO::of).toList();
    }

    @Override
    public List<CouponVO> listAll() {
        return couponMapper.selectList(Wrappers.<Coupon>lambdaQuery().orderByAsc(Coupon::getId))
                .stream().map(CouponVO::of).toList();
    }

    @Override
    public CouponVO create(CouponCreateRequest request) {
        if (request.getMinus() == null || request.getMinus().compareTo(BigDecimal.ZERO) <= 0) {
            throw new BizException("请填写有效的优惠金额");
        }
        Coupon coupon = new Coupon();
        coupon.setThreshold(request.getThreshold() == null ? BigDecimal.ZERO : request.getThreshold());
        coupon.setMinus(request.getMinus());
        if (coupon.getThreshold().compareTo(BigDecimal.ZERO) > 0 && coupon.getThreshold().compareTo(coupon.getMinus()) <= 0) {
            throw new BizException("使用门槛需大于优惠金额");
        }
        coupon.setLabel(coupon.getThreshold().compareTo(BigDecimal.ZERO) > 0
                ? "满 " + coupon.getThreshold().stripTrailingZeros().toPlainString() + " 减 " + coupon.getMinus().stripTrailingZeros().toPlainString()
                : "无门槛减 " + coupon.getMinus().stripTrailingZeros().toPlainString());
        coupon.setStatus(ACTIVE);
        coupon.setStartAt(request.getStartAt());
        coupon.setEndAt(request.getEndAt());
        coupon.setClaimed(0);
        coupon.setUsed(0);
        couponMapper.insert(coupon);
        return CouponVO.of(couponMapper.selectById(coupon.getId()));
    }

    @Override
    public CouponVO toggleStatus(Long id) {
        Coupon coupon = couponMapper.selectById(id);
        if (coupon == null) {
            throw new BizException(404, "优惠券不存在");
        }
        coupon.setStatus(ACTIVE.equals(coupon.getStatus()) ? DISABLED : ACTIVE);
        couponMapper.updateById(coupon);
        return CouponVO.of(coupon);
    }

    @Override
    public CouponVO bestFor(BigDecimal amount, Long preferredId) {
        List<Coupon> active = couponMapper.selectList(Wrappers.<Coupon>lambdaQuery().eq(Coupon::getStatus, ACTIVE));
        if (preferredId != null) {
            Coupon preferred = active.stream().filter(c -> c.getId().equals(preferredId)).findFirst().orElse(null);
            if (preferred != null && amount.compareTo(preferred.getThreshold()) >= 0) {
                return CouponVO.of(preferred);
            }
        }
        return active.stream()
                .filter(c -> amount.compareTo(c.getThreshold()) >= 0)
                .max(Comparator.comparing(Coupon::getMinus))
                .map(CouponVO::of)
                .orElse(null);
    }

    @Override
    public void markUsed(Long id) {
        Coupon coupon = couponMapper.selectById(id);
        if (coupon == null) {
            return;
        }
        coupon.setUsed((coupon.getUsed() == null ? 0 : coupon.getUsed()) + 1);
        coupon.setClaimed((coupon.getClaimed() == null ? 0 : coupon.getClaimed()) + 1);
        couponMapper.updateById(coupon);
    }
}
