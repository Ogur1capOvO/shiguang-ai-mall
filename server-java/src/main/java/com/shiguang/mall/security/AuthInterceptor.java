package com.shiguang.mall.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.account.entity.Account;
import com.shiguang.mall.modules.account.mapper.AccountMapper;
import io.jsonwebtoken.Claims;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;

/**
 * 登录拦截器
 *  1. 解析 Authorization: Bearer <token>
 *  2. 回表校验账号仍然存在且状态为「正常」（停用后旧票据立即失效）
 *  3. /api/admin/** 额外要求 role = admin
 */
@Component
@RequiredArgsConstructor
public class AuthInterceptor implements HandlerInterceptor {

    private final JwtUtil jwtUtil;
    private final AccountMapper accountMapper;
    private final UserContext userContext;
    private final ObjectMapper objectMapper;

    @Override
    public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler) throws Exception {
        String header = request.getHeader("Authorization");
        String token = header != null && header.startsWith("Bearer ") ? header.substring(7) : null;
        Claims claims = token == null ? null : jwtUtil.parse(token);
        if (claims == null) {
            write(response, 401, "登录状态已失效，请重新登录");
            return false;
        }

        Account db;
        try {
            db = accountMapper.selectById(Long.valueOf(claims.getSubject()));
        } catch (NumberFormatException e) {
            db = null;
        }
        if (db == null || !"正常".equals(db.getStatus())) {
            write(response, 401, "登录状态已失效，请重新登录");
            return false;
        }

        LoginAccount login = new LoginAccount(db.getId(), db.getAccount(), db.getName(), db.getRole());
        userContext.set(login);

        if (request.getRequestURI().startsWith("/api/admin/") && !login.isAdmin()) {
            write(response, 403, "没有管理员权限");
            return false;
        }
        return true;
    }

    @Override
    public void afterCompletion(HttpServletRequest request, HttpServletResponse response, Object handler, Exception ex) {
        userContext.clear();
    }

    private void write(HttpServletResponse response, int code, String message) throws Exception {
        response.setStatus(code);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding("UTF-8");
        response.getWriter().write(objectMapper.writeValueAsString(Result.fail(code, message)));
    }
}
