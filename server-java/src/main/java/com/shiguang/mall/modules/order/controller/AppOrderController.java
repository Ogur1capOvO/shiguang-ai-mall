package com.shiguang.mall.modules.order.controller;

import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.order.dto.CreateOrderRequest;
import com.shiguang.mall.modules.order.dto.OrderVO;
import com.shiguang.mall.modules.order.dto.ProfileResponse;
import com.shiguang.mall.modules.order.service.OrderService;
import com.shiguang.mall.security.UserContext;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

/**
 * 买家订单 / 个人中心（需要登录）
 */
@RestController
@RequestMapping("/api/app")
@RequiredArgsConstructor
public class AppOrderController {

    private final OrderService orderService;
    private final UserContext userContext;

    @PostMapping("/orders")
    public Result<OrderVO> create(@RequestBody(required = false) CreateOrderRequest request) {
        CreateOrderRequest body = request == null ? new CreateOrderRequest() : request;
        return Result.ok(orderService.create(userContext.require().id(), body), "下单成功");
    }

    /** 我的订单（可按状态筛选：待付款 / 待发货 / 待收货 / 已完成 / 已取消） */
    @GetMapping("/orders")
    public Result<List<OrderVO>> mine(@RequestParam(required = false) String status) {
        return Result.ok(orderService.mine(userContext.require().id(), status));
    }

    @GetMapping("/orders/{orderNo}")
    public Result<OrderVO> detail(@PathVariable String orderNo) {
        return Result.ok(orderService.mineDetail(userContext.require().id(), orderNo));
    }

    /** 付款（演示：直接标记为已付款，进入待发货） */
    @PostMapping("/orders/{orderNo}/pay")
    public Result<OrderVO> pay(@PathVariable String orderNo) {
        return Result.ok(orderService.pay(userContext.require().id(), orderNo), "支付成功，等待商家发货");
    }

    /** 确认收货（已发货 → 已完成） */
    @PostMapping("/orders/{orderNo}/receive")
    public Result<OrderVO> receive(@PathVariable String orderNo) {
        return Result.ok(orderService.receive(userContext.require().id(), orderNo), "已确认收货，交易完成");
    }

    /** 再来一单：商品重新加入购物车 */
    @PostMapping("/orders/{orderNo}/reorder")
    public Result<Map<String, Object>> reorder(@PathVariable String orderNo) {
        int count = orderService.reorder(userContext.require().id(), orderNo);
        return Result.ok(Map.of("count", count), count > 0 ? "已加入购物车 " + count + " 件商品" : "商品已下架，无法再来一单");
    }

    /** 取消订单（待付款 / 待发货，库存退回） */
    @PostMapping("/orders/{orderNo}/cancel")
    public Result<OrderVO> cancel(@PathVariable String orderNo) {
        return Result.ok(orderService.cancel(userContext.require().id(), orderNo), "订单已取消");
    }

    @GetMapping("/profile")
    public Result<ProfileResponse> profile() {
        return Result.ok(orderService.profile(userContext.require().id()));
    }
}
