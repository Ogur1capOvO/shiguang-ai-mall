package com.shiguang.mall.modules.system.controller;

import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.account.mapper.AccountMapper;
import com.shiguang.mall.modules.cart.mapper.CartItemMapper;
import com.shiguang.mall.modules.category.mapper.CategoryMapper;
import com.shiguang.mall.modules.coupon.mapper.CouponMapper;
import com.shiguang.mall.modules.member.mapper.MemberMapper;
import com.shiguang.mall.modules.order.mapper.OrderMapper;
import com.shiguang.mall.modules.product.mapper.ProductMapper;
import com.shiguang.mall.modules.system.service.DemoResetService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 演示数据：查看当前库内数据量 / 重置订单购物车优惠券（管理员）
 */
@RestController
@RequestMapping("/api/admin/demo")
@RequiredArgsConstructor
public class DemoController {

    private final DemoResetService demoResetService;
    private final AccountMapper accountMapper;
    private final MemberMapper memberMapper;
    private final CategoryMapper categoryMapper;
    private final ProductMapper productMapper;
    private final OrderMapper orderMapper;
    private final CouponMapper couponMapper;
    private final CartItemMapper cartMapper;

    @GetMapping("/status")
    public Result<Map<String, Object>> status() {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("accounts", accountMapper.selectCount(null));
        data.put("members", memberMapper.selectCount(null));
        data.put("categories", categoryMapper.selectCount(null));
        data.put("products", productMapper.selectCount(null));
        data.put("orders", orderMapper.selectCount(null));
        data.put("coupons", couponMapper.selectCount(null));
        data.put("cartItems", cartMapper.selectCount(null));
        data.put("datasource", "MySQL");
        return Result.ok(data);
    }

    @PostMapping("/reset")
    public Result<Map<String, Object>> reset() {
        return Result.ok(demoResetService.reset(), "演示数据已重置（订单/购物车/优惠券）");
    }
}
