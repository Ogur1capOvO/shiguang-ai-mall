package com.shiguang.mall.modules.auth.service.impl;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.shiguang.mall.common.BizException;
import com.shiguang.mall.modules.account.dto.AccountVO;
import com.shiguang.mall.modules.account.entity.Account;
import com.shiguang.mall.modules.account.mapper.AccountMapper;
import com.shiguang.mall.modules.auth.dto.LoginRequest;
import com.shiguang.mall.modules.auth.dto.LoginVO;
import com.shiguang.mall.modules.auth.dto.RegisterRequest;
import com.shiguang.mall.modules.auth.entity.LoginLog;
import com.shiguang.mall.modules.auth.mapper.LoginLogMapper;
import com.shiguang.mall.modules.auth.service.AuthService;
import com.shiguang.mall.modules.member.entity.Member;
import com.shiguang.mall.modules.member.mapper.MemberMapper;
import com.shiguang.mall.security.JwtUtil;
import com.shiguang.mall.security.UserContext;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.time.LocalDateTime;

@Service
@RequiredArgsConstructor
public class AuthServiceImpl implements AuthService {

    /** 统一口径：不区分「账号不存在」和「密码错误」，避免被用来枚举账号 */
    private static final String BAD_CREDENTIALS = "账号或密码不正确";

    private final AccountMapper accountMapper;
    private final LoginLogMapper loginLogMapper;
    private final PasswordEncoder passwordEncoder;
    private final JwtUtil jwtUtil;
    private final UserContext userContext;
    private final MemberMapper memberMapper;

    /** 窗口期内允许的最大失败次数 */
    @Value("${mall.security.login.max-fails:5}")
    private int maxFails;

    /** 失败计数窗口 / 锁定时长（分钟） */
    @Value("${mall.security.login.lock-minutes:10}")
    private int lockMinutes;

    @Override
    public LoginVO login(LoginRequest request, String ip) {
        String account = request.getAccount().trim();

        // 1. 限流：窗口期内失败过多直接拒绝，防止暴力破解
        long fails = countRecentFails(account);
        if (fails >= maxFails) {
            throw new BizException(429, "登录尝试过于频繁，请 " + lockMinutes + " 分钟后再试");
        }

        // 2. 校验账号与密码（两种情况返回同一提示）
        Account db = accountMapper.selectOne(
                Wrappers.<Account>lambdaQuery().eq(Account::getAccount, account).last("LIMIT 1"));
        if (db == null || !passwordEncoder.matches(request.getPassword(), db.getPassword())) {
            writeLog(account, false, db == null ? "账号不存在" : "密码错误", ip);
            throw new BizException(BAD_CREDENTIALS);
        }

        if (!"正常".equals(db.getStatus())) {
            writeLog(account, false, "账号已禁用", ip);
            throw new BizException(403, "该账号已被禁用，请联系平台运维");
        }

        String loginAs = StringUtils.hasText(request.getLoginAs()) ? request.getLoginAs() : "";
        if ("admin".equals(loginAs) && !"admin".equals(db.getRole())) {
            writeLog(account, false, "非管理员账号尝试登录后台", ip);
            throw new BizException(403, "该账号不是管理员账号");
        }
        if ("user".equals(loginAs) && !"user".equals(db.getRole())) {
            writeLog(account, false, "管理员账号尝试登录商城", ip);
            throw new BizException(403, "该账号不是买家账号");
        }

        writeLog(account, true, "登录成功", ip);
        return buildLogin(db);
    }

    @Override
    public LoginVO register(RegisterRequest request, String ip) {
        String account = request.getAccount().trim();
        Long exists = accountMapper.selectCount(
                Wrappers.<Account>lambdaQuery().eq(Account::getAccount, account));
        if (exists != null && exists > 0) {
            throw new BizException(409, "该账号已被注册");
        }
        String name = StringUtils.hasText(request.getName()) ? request.getName().trim() : account;
        Account created = new Account();
        created.setAccount(account);
        created.setPassword(passwordEncoder.encode(request.getPassword()));
        created.setName(name);
        created.setRole("user");
        created.setPhone(account.matches("^1\\d{10}$") ? account : "");
        created.setStatus("正常");
        accountMapper.insert(created);
        // 注册即建会员档案，保证「买家账号 ↔ 会员档案」一一对应
        Member member = new Member();
        member.setAccountId(created.getId());
        member.setLevel("普通会员");
        member.setGrowth(0);
        member.setCollect(0);
        member.setFootprint(0);
        member.setPoints(0);
        member.setAddresses(0);
        memberMapper.insert(member);
        writeLog(account, true, "注册并登录", ip);
        return buildLogin(accountMapper.selectById(created.getId()));
    }

    @Override
    public AccountVO current() {
        Long id = userContext.require().id();
        Account db = accountMapper.selectById(id);
        if (db == null) {
            throw new BizException(401, "登录状态已失效，请重新登录");
        }
        return AccountVO.of(db);
    }

    /* ---------------- 内部 ---------------- */

    private long countRecentFails(String account) {
        Long count = loginLogMapper.selectCount(Wrappers.<LoginLog>lambdaQuery()
                .eq(LoginLog::getAccount, account)
                .eq(LoginLog::getOk, false)
                .ge(LoginLog::getCreatedAt, LocalDateTime.now().minusMinutes(lockMinutes)));
        return count == null ? 0 : count;
    }

    private void writeLog(String account, boolean ok, String message, String ip) {
        try {
            LoginLog log = new LoginLog();
            log.setAccount(account);
            log.setOk(ok);
            log.setMessage(message);
            log.setIp(ip);
            loginLogMapper.insert(log);
        } catch (Exception ignore) {
            // 日志失败不影响登录主流程
        }
    }

    private LoginVO buildLogin(Account db) {
        String token = jwtUtil.create(db.getId(), db.getAccount(), db.getRole());
        return new LoginVO(token, jwtUtil.getTtlSeconds(), AccountVO.of(db));
    }
}
