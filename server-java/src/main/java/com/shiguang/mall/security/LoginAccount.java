package com.shiguang.mall.security;

/**
 * 当前登录账号（拦截器解析后放进 ThreadLocal，controller/service 通过 UserContext 取）
 */
public record LoginAccount(Long id, String account, String name, String role) {

    public boolean isAdmin() {
        return "admin".equals(role);
    }
}
