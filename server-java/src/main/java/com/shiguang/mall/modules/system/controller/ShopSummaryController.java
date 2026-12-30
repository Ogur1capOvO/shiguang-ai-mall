package com.shiguang.mall.modules.system.controller;

import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.system.service.DashboardService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/**
 * 商城端公开的经营数据（登录页左侧数据卡用）
 */
@RestController
@RequestMapping("/api/shop")
@RequiredArgsConstructor
public class ShopSummaryController {

    private final DashboardService dashboardService;

    @GetMapping("/login-summary")
    public Result<Map<String, Object>> loginSummary() {
        return Result.ok(dashboardService.loginSummary());
    }
}
