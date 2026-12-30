package com.shiguang.mall.security;

import com.shiguang.mall.common.BizException;
import org.springframework.stereotype.Component;

/**
 * 当前请求的登录账号上下文
 */
@Component
public class UserContext {

    private static final ThreadLocal<LoginAccount> HOLDER = new ThreadLocal<>();

    public void set(LoginAccount account) {
        HOLDER.set(account);
    }

    public void clear() {
        HOLDER.remove();
    }

    public LoginAccount get() {
        return HOLDER.get();
    }

    /** 取当前登录账号，取不到就 401 */
    public LoginAccount require() {
        LoginAccount account = HOLDER.get();
        if (account == null) {
            throw new BizException(401, "登录状态已失效，请重新登录");
        }
        return account;
    }
}
