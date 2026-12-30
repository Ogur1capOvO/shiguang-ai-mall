package com.shiguang.mall.modules.setting.controller;

import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.setting.dto.SettingsRequest;
import com.shiguang.mall.modules.setting.entity.ShopSetting;
import com.shiguang.mall.modules.setting.service.SettingsService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 店铺设置（管理员）
 */
@RestController
@RequestMapping("/api/admin/settings")
@RequiredArgsConstructor
public class SettingsController {

    private final SettingsService settingsService;

    @GetMapping
    public Result<ShopSetting> get() {
        return Result.ok(settingsService.get());
    }

    @PutMapping
    public Result<ShopSetting> update(@Valid @RequestBody SettingsRequest request) {
        return Result.ok(settingsService.update(request), "设置已保存");
    }
}
