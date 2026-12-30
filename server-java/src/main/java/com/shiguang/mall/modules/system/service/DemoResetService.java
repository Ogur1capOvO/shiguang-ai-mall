package com.shiguang.mall.modules.system.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.shiguang.mall.bootstrap.OrderSeeder;
import com.shiguang.mall.modules.cart.entity.CartItem;
import com.shiguang.mall.modules.auth.entity.LoginLog;
import com.shiguang.mall.modules.auth.mapper.LoginLogMapper;
import com.shiguang.mall.modules.cart.mapper.CartItemMapper;
import com.shiguang.mall.modules.coupon.entity.Coupon;
import com.shiguang.mall.modules.coupon.mapper.CouponMapper;
import com.shiguang.mall.modules.order.entity.OrderItem;
import com.shiguang.mall.modules.order.mapper.OrderItemMapper;
import com.shiguang.mall.modules.order.mapper.OrderMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 演示数据重置：把订单 / 购物车 / 优惠券恢复成种子状态
 * （商品与账号保留，避免误删管理员改动）
 */
@Service
@RequiredArgsConstructor
public class DemoResetService {

    private final OrderMapper orderMapper;
    private final OrderItemMapper orderItemMapper;
    private final CartItemMapper cartMapper;
    private final CouponMapper couponMapper;
    private final LoginLogMapper loginLogMapper;
    private final OrderSeeder orderSeeder;

    @Transactional
    public Map<String, Object> reset() {
        orderItemMapper.delete(Wrappers.<OrderItem>lambdaQuery());
        orderMapper.delete(Wrappers.emptyWrapper());
        cartMapper.delete(Wrappers.<CartItem>lambdaQuery());
        couponMapper.delete(Wrappers.<Coupon>lambdaQuery());
        // 登录失败计数存在登录日志里，重置演示数据时一并清掉
        loginLogMapper.delete(Wrappers.<LoginLog>lambdaQuery());
        orderSeeder.reseed();

        Map<String, Object> data = new LinkedHashMap<>();
        data.put("orders", orderMapper.selectCount(null));
        data.put("orderItems", orderItemMapper.selectCount(null));
        data.put("coupons", couponMapper.selectCount(null));
        data.put("carts", 0);
        return data;
    }
}
