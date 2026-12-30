package com.shiguang.mall.modules.account.service.impl;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.shiguang.mall.common.BizException;
import com.shiguang.mall.common.PageResult;
import com.shiguang.mall.modules.account.dto.AccountCreateRequest;
import com.shiguang.mall.modules.account.dto.AccountPageResponse;
import com.shiguang.mall.modules.account.dto.AccountVO;
import com.shiguang.mall.modules.account.entity.Account;
import com.shiguang.mall.modules.account.mapper.AccountMapper;
import com.shiguang.mall.modules.account.service.AccountService;
import com.shiguang.mall.modules.cart.entity.CartItem;
import com.shiguang.mall.modules.cart.mapper.CartItemMapper;
import com.shiguang.mall.modules.member.entity.Member;
import com.shiguang.mall.modules.member.mapper.MemberMapper;
import com.shiguang.mall.security.LoginAccount;
import com.shiguang.mall.security.UserContext;
import lombok.RequiredArgsConstructor;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.Map;

@Service
@RequiredArgsConstructor
public class AccountServiceImpl implements AccountService {

    private static final String ROLE_ADMIN = "admin";
    private static final String STATUS_NORMAL = "正常";
    private static final String STATUS_DISABLED = "已禁用";

    private final AccountMapper accountMapper;
    private final PasswordEncoder passwordEncoder;
    private final UserContext userContext;
    private final MemberMapper memberMapper;
    private final CartItemMapper cartMapper;

    @Override
    public AccountPageResponse page(String keyword, String role, long pageNo, long size) {
        var query = Wrappers.<Account>lambdaQuery();
        if (StringUtils.hasText(keyword)) {
            String kw = keyword.trim();
            query.and(w -> w.like(Account::getAccount, kw)
                    .or().like(Account::getName, kw)
                    .or().like(Account::getPhone, kw));
        }
        if (ROLE_ADMIN.equals(role) || "user".equals(role)) {
            query.eq(Account::getRole, role);
        }
        // 管理员排前面，再按 id 升序，和前端表格的预期一致
        query.last("ORDER BY (role = 'admin') DESC, id ASC");

        Page<Account> page = accountMapper.selectPage(new Page<>(Math.max(1, pageNo), Math.min(50, Math.max(1, size))), query);
        PageResult<AccountVO> pageResult = PageResult.of(page, AccountVO::of);

        Map<String, Long> summary = new LinkedHashMap<>();
        summary.put("total", count(null, null));
        summary.put("admins", count(ROLE_ADMIN, null));
        summary.put("users", count("user", null));
        summary.put("disabled", count(null, STATUS_DISABLED));
        return AccountPageResponse.of(pageResult, summary);
    }

    @Override
    public AccountVO create(AccountCreateRequest request) {
        String account = request.getAccount().trim();
        Long exists = accountMapper.selectCount(
                Wrappers.<Account>lambdaQuery().eq(Account::getAccount, account));
        if (exists != null && exists > 0) {
            throw new BizException(409, "该账号已存在");
        }
        Account entity = new Account();
        entity.setAccount(account);
        entity.setPassword(passwordEncoder.encode(request.getPassword()));
        entity.setName(StringUtils.hasText(request.getName()) ? request.getName().trim() : account);
        entity.setRole(request.getRole());
        entity.setPhone(StringUtils.hasText(request.getPhone()) ? request.getPhone().trim() : "");
        entity.setStatus(STATUS_NORMAL);
        accountMapper.insert(entity);
        return AccountVO.of(accountMapper.selectById(entity.getId()));
    }

    @Override
    public void delete(Long id) {
        Account target = requireAccount(id);
        LoginAccount me = userContext.require();
        if (target.getId().equals(me.id())) {
            throw new BizException("不能删除当前登录的账号");
        }
        if (ROLE_ADMIN.equals(target.getRole()) && countAdmins() <= 1) {
            throw new BizException("至少要保留一个管理员账号");
        }
        // 连带清理会员档案与购物车（订单保留：里面是下单时的快照，便于对账）
        memberMapper.delete(Wrappers.<Member>lambdaQuery().eq(Member::getAccountId, id));
        cartMapper.delete(Wrappers.<CartItem>lambdaQuery().eq(CartItem::getAccountId, id));
        accountMapper.deleteById(id);
    }

    @Override
    public AccountVO updateStatus(Long id, String status) {
        Account target = requireAccount(id);
        String next = STATUS_DISABLED.equals(status) ? STATUS_DISABLED : STATUS_NORMAL;
        LoginAccount me = userContext.require();

        if (target.getId().equals(me.id()) && STATUS_DISABLED.equals(next)) {
            throw new BizException("不能停用当前登录的账号");
        }
        if (ROLE_ADMIN.equals(target.getRole()) && STATUS_DISABLED.equals(next) && countAdmins() <= 1) {
            throw new BizException("至少要保留一个可用的管理员账号");
        }

        Account update = new Account();
        update.setId(target.getId());
        update.setStatus(next);
        update.setUpdatedAt(LocalDateTime.now());
        accountMapper.updateById(update);
        return AccountVO.of(accountMapper.selectById(id));
    }

    private Account requireAccount(Long id) {
        Account account = accountMapper.selectById(id);
        if (account == null) {
            throw new BizException(404, "账号不存在");
        }
        return account;
    }

    private long countAdmins() {
        return count(ROLE_ADMIN, null);
    }

    private long count(String role, String status) {
        var query = Wrappers.<Account>lambdaQuery();
        if (role != null) {
            query.eq(Account::getRole, role);
        }
        if (status != null) {
            query.eq(Account::getStatus, status);
        }
        Long n = accountMapper.selectCount(query);
        return n == null ? 0 : n;
    }
}
