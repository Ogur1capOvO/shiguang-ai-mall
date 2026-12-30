package com.shiguang.mall.modules.setting.service;

import com.shiguang.mall.modules.setting.dto.SettingsRequest;
import com.shiguang.mall.modules.setting.entity.ShopSetting;

public interface SettingsService {

    /** 读取设置（没有就落一条默认值） */
    ShopSetting get();

    /** 保存设置 */
    ShopSetting update(SettingsRequest request);
}
