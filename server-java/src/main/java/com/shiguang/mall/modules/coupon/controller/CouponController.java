package com.shiguang.mall.modules.coupon.controller;

import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.coupon.dto.CouponCreateRequest;
import com.shiguang.mall.modules.coupon.dto.CouponVO;
import com.shiguang.mall.modules.coupon.service.CouponService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 优惠券：商城端只读进行中的券，后台可管理
 */
@RestController
@RequiredArgsConstructor
public class CouponController {

    private final CouponService couponService;

    /** 商城：购物车顶部展示的可用券（匿名可访问） */
    @GetMapping("/api/shop/coupons")
    public Result<List<CouponVO>> shopList() {
        return Result.ok(couponService.listActive());
    }

    @GetMapping("/api/admin/coupons")
    public Result<Map<String, Object>> adminList() {
        List<CouponVO> list = couponService.listAll();
        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("total", list.size());
        summary.put("active", list.stream().filter(c -> "进行中".equals(c.getStatus())).count());
        summary.put("claimed", list.stream().mapToInt(c -> c.getClaimed() == null ? 0 : c.getClaimed()).sum());
        summary.put("used", list.stream().mapToInt(c -> c.getUsed() == null ? 0 : c.getUsed()).sum());
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("list", list);
        data.put("summary", summary);
        return Result.ok(data);
    }

    @PostMapping("/api/admin/coupons")
    public Result<CouponVO> create(@Valid @RequestBody CouponCreateRequest request) {
        return Result.ok(couponService.create(request), "优惠券已创建");
    }

    @PatchMapping("/api/admin/coupons/{id}/status")
    public Result<CouponVO> toggleStatus(@PathVariable Long id) {
        CouponVO vo = couponService.toggleStatus(id);
        return Result.ok(vo, "进行中".equals(vo.getStatus()) ? "优惠券已启用" : "优惠券已停用");
    }
}
