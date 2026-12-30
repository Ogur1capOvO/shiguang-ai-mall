package com.shiguang.mall.bootstrap;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.shiguang.mall.modules.account.entity.Account;
import com.shiguang.mall.modules.account.mapper.AccountMapper;
import com.shiguang.mall.modules.member.entity.Member;
import com.shiguang.mall.modules.member.mapper.MemberMapper;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

/**
 * 演示会员种子：补齐 12 个买家账号 + 会员档案（已存在就跳过）
 * 账号口令统一 123456，方便在商城里切换身份试功能
 */
@Slf4j
@Component
@org.springframework.core.annotation.Order(4)
@RequiredArgsConstructor
@ConditionalOnProperty(name = "mall.seed.enabled", havingValue = "true", matchIfMissing = true)
public class MemberSeeder implements ApplicationRunner {

    /** 手机号、昵称、等级、成长值、收藏、足迹、积分、地址 */
    private static final Object[][] MEMBERS = {
            {"13800004210", "林小满", "普通会员", 1280, 0, 6, 128, 3},
            {"13812344210", "陈嘉禾", "黄金会员", 8620, 0, 0, 620, 2},
            {"13912348823", "王雨桐", "黄金会员", 6400, 0, 0, 480, 1},
            {"13712346098", "李泽楷", "普通会员", 320, 0, 0, 32, 1},
            {"13612347754", "赵敏", "钻石会员", 16800, 0, 0, 1680, 4},
            {"13512342280", "孙悦", "普通会员", 120, 0, 0, 12, 1},
            {"13412341907", "周子豪", "白银会员", 2100, 0, 0, 210, 2},
            {"13312345541", "吴桐", "普通会员", 260, 0, 0, 26, 1},
            {"13212348816", "郑一帆", "白银会员", 1900, 0, 0, 190, 1},
            {"13112343322", "冯晓", "普通会员", 0, 0, 0, 0, 0},
            {"13012347788", "许清", "黄金会员", 7200, 0, 0, 720, 2},
            {"13912340099", "何冉", "普通会员", 480, 0, 0, 48, 1}
    };

    /** 演示用：这几个会员账号处于「已禁用」状态 */
    private static final String DISABLED_PHONE = "13312345541";

    private final AccountMapper accountMapper;
    private final MemberMapper memberMapper;
    private final PasswordEncoder passwordEncoder;

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        int created = 0;
        for (Object[] row : MEMBERS) {
            String phone = (String) row[0];
            Account account = accountMapper.selectOne(Wrappers.<Account>lambdaQuery()
                    .eq(Account::getAccount, phone).last("LIMIT 1"));
            if (account == null) {
                account = new Account();
                account.setAccount(phone);
                account.setPassword(passwordEncoder.encode("123456"));
                account.setName((String) row[1]);
                account.setRole("user");
                account.setPhone(phone);
                account.setStatus(DISABLED_PHONE.equals(phone) ? "已禁用" : "正常");
                accountMapper.insert(account);
                created++;
            }

            Long exists = memberMapper.selectCount(Wrappers.<Member>lambdaQuery()
                    .eq(Member::getAccountId, account.getId()));
            if (exists != null && exists > 0) {
                continue;
            }
            Member member = new Member();
            member.setAccountId(account.getId());
            member.setLevel((String) row[2]);
            member.setGrowth((Integer) row[3]);
            member.setCollect((Integer) row[4]);
            member.setFootprint((Integer) row[5]);
            member.setPoints((Integer) row[6]);
            member.setAddresses((Integer) row[7]);
            memberMapper.insert(member);
        }
        backfillMissingMembers();
        if (created > 0) {
            log.info("[seed] 已补齐 {} 个买家账号与会员档案", created);
        }
    }

    /** 任何买家账号都应该有会员档案（注册流程/历史数据兜底） */
    private void backfillMissingMembers() {
        int filled = 0;
        for (Account account : accountMapper.selectList(Wrappers.<Account>lambdaQuery().eq(Account::getRole, "user"))) {
            Long exists = memberMapper.selectCount(Wrappers.<Member>lambdaQuery()
                    .eq(Member::getAccountId, account.getId()));
            if (exists != null && exists > 0) {
                continue;
            }
            Member member = new Member();
            member.setAccountId(account.getId());
            member.setLevel("普通会员");
            member.setGrowth(0);
            member.setCollect(0);
            member.setFootprint(0);
            member.setPoints(0);
            member.setAddresses(0);
            memberMapper.insert(member);
            filled++;
        }
        if (filled > 0) {
            log.info("[seed] 为 {} 个买家账号补齐会员档案", filled);
        }
    }
}
