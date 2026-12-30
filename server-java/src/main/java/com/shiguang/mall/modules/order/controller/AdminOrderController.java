package com.shiguang.mall.modules.order.controller;

import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.order.dto.OrderPageResponse;
import com.shiguang.mall.modules.order.dto.OrderVO;
import com.shiguang.mall.modules.order.service.OrderService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * 订单管理（管理员）
 */
@RestController
@RequestMapping("/api/admin/orders")
@RequiredArgsConstructor
public class AdminOrderController {

    private final OrderService orderService;

    @GetMapping
    public Result<OrderPageResponse> page(@RequestParam(required = false) String status,
                                          @RequestParam(required = false) String keyword,
                                          @RequestParam(defaultValue = "1") long page,
                                          @RequestParam(defaultValue = "8") long size) {
        return Result.ok(orderService.adminPage(status, keyword, page, size));
    }

    @GetMapping("/{orderNo}")
    public Result<OrderVO> detail(@PathVariable String orderNo) {
        return Result.ok(orderService.byNo(orderNo));
    }

    @PatchMapping("/{orderNo}/ship")
    public Result<OrderVO> ship(@PathVariable String orderNo) {
        return Result.ok(orderService.ship(orderNo), "订单已发货");
    }

    @org.springframework.web.bind.annotation.DeleteMapping("/{orderNo}")
    public Result<Void> delete(@PathVariable String orderNo) {
        orderService.delete(orderNo);
        return Result.ok(null, "订单已删除");
    }

    @PatchMapping("/{orderNo}/urge")
    public Result<OrderVO> urge(@PathVariable String orderNo) {
        return Result.ok(orderService.urge(orderNo), "已发送催付提醒（演示）");
    }
}
