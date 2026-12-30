package com.shiguang.mall.modules.setting.service.impl;

import com.shiguang.mall.modules.setting.dto.SettingsRequest;
import com.shiguang.mall.modules.setting.entity.ShopSetting;
import com.shiguang.mall.modules.setting.mapper.ShopSettingMapper;
import com.shiguang.mall.modules.setting.service.SettingsService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Service
@RequiredArgsConstructor
public class SettingsServiceImpl implements SettingsService {

    private static final long SETTING_ID = 1L;

    private final ShopSettingMapper settingMapper;

    @Override
    @Transactional
    public ShopSetting get() {
        ShopSetting setting = settingMapper.selectById(SETTING_ID);
        if (setting != null) {
            return setting;
        }
        ShopSetting defaults = new ShopSetting();
        defaults.setId(SETTING_ID);
        defaults.setName("拾光市集");
        defaults.setSlogan("让每一次开箱，都值得期待");
        defaults.setServicePhone("400-820-1024");
        defaults.setWorkTime("每天 09:00 - 21:00");
        defaults.setFreeShipThreshold(BigDecimal.valueOf(99));
        defaults.setShippingFee(BigDecimal.valueOf(8));
        defaults.setNoReasonDays(7);
        defaults.setAutoConfirmDays(10);
        defaults.setStockWarn(100);
        defaults.setAllowGuestCart(true);
        defaults.setInvoice(true);
        defaults.setRemark("秋季焕新活动期间，全场满 300 减 50。");
        defaults.setUpdatedAt(LocalDateTime.now());
        settingMapper.insert(defaults);
        return defaults;
    }

    @Override
    @Transactional
    public ShopSetting update(SettingsRequest request) {
        ShopSetting setting = get();
        setting.setName(request.getName().trim());
        setting.setSlogan(request.getSlogan());
        setting.setServicePhone(request.getServicePhone());
        setting.setWorkTime(request.getWorkTime());
        if (request.getFreeShipThreshold() != null) {
            setting.setFreeShipThreshold(request.getFreeShipThreshold());
        }
        if (request.getShippingFee() != null) {
            setting.setShippingFee(request.getShippingFee());
        }
        if (request.getNoReasonDays() != null) {
            setting.setNoReasonDays(request.getNoReasonDays());
        }
        if (request.getAutoConfirmDays() != null) {
            setting.setAutoConfirmDays(request.getAutoConfirmDays());
        }
        if (request.getStockWarn() != null) {
            setting.setStockWarn(request.getStockWarn());
        }
        if (request.getAllowGuestCart() != null) {
            setting.setAllowGuestCart(request.getAllowGuestCart());
        }
        if (request.getInvoice() != null) {
            setting.setInvoice(request.getInvoice());
        }
        setting.setRemark(request.getRemark());
        setting.setUpdatedAt(LocalDateTime.now());
        settingMapper.updateById(setting);
        return setting;
    }
}
