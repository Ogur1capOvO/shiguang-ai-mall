package com.shiguang.mall.bootstrap;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.shiguang.mall.modules.account.entity.Account;
import com.shiguang.mall.modules.account.mapper.AccountMapper;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

/**
 * 首次启动种入演示账号（表里已有数据就跳过，不会覆盖你改过的密码）
 * 可用 mall.seed.enabled=false 关闭
 */
@Slf4j
@Component
@RequiredArgsConstructor
@ConditionalOnProperty(name = "mall.seed.enabled", havingValue = "true", matchIfMissing = true)
public class AccountSeeder implements ApplicationRunner {

    private final AccountMapper accountMapper;
    private final PasswordEncoder passwordEncoder;

    @Override
    public void run(ApplicationArguments args) {
        Long count = accountMapper.selectCount(Wrappers.emptyWrapper());
        if (count != null && count > 0) {
            log.info("[seed] 账号表已有 {} 条数据，跳过种子", count);
            return;
        }
        accountMapper.insert(of("admin@shiguang.com", "admin123", "林掌柜", "admin", "13800000000"));
        accountMapper.insert(of("13800004210", "123456", "林小满", "user", "13800004210"));
        log.info("[seed] 已种入演示账号：admin@shiguang.com / 13800004210");
    }

    private Account of(String account, String rawPassword, String name, String role, String phone) {
        Account entity = new Account();
        entity.setAccount(account);
        entity.setPassword(passwordEncoder.encode(rawPassword));
        entity.setName(name);
        entity.setRole(role);
        entity.setPhone(phone);
        entity.setStatus("正常");
        return entity;
    }
}
