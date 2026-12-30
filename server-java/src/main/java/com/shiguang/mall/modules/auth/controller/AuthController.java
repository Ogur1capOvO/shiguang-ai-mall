package com.shiguang.mall.modules.auth.controller;

import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.account.dto.AccountVO;
import com.shiguang.mall.modules.auth.dto.LoginRequest;
import com.shiguang.mall.modules.auth.dto.LoginVO;
import com.shiguang.mall.modules.auth.dto.RegisterRequest;
import com.shiguang.mall.modules.auth.service.AuthService;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 登录 / 注册 / 当前账号
 *
 * 两个入口分开：/admin/login 只接受管理员，/user/login 只接受买家，
 * 避免同一个接口被用来"换个参数就能进后台"。
 */
@RestController
@RequestMapping("/api/auth")
@RequiredArgsConstructor
public class AuthController {

    private final AuthService authService;

    /** 后台管理端登录 */
    @PostMapping("/admin/login")
    public Result<LoginVO> adminLogin(@Valid @RequestBody LoginRequest request, HttpServletRequest servletRequest) {
        request.setLoginAs("admin");
        return Result.ok(authService.login(request, clientIp(servletRequest)));
    }

    /** 商城买家登录 */
    @PostMapping("/user/login")
    public Result<LoginVO> userLogin(@Valid @RequestBody LoginRequest request, HttpServletRequest servletRequest) {
        request.setLoginAs("user");
        return Result.ok(authService.login(request, clientIp(servletRequest)));
    }

    /** 兼容入口（script/旧客户端用），角色由 loginAs 决定 */
    @PostMapping("/login")
    public Result<LoginVO> login(@Valid @RequestBody LoginRequest request, HttpServletRequest servletRequest) {
        return Result.ok(authService.login(request, clientIp(servletRequest)));
    }

    @PostMapping("/register")
    public Result<LoginVO> register(@Valid @RequestBody RegisterRequest request, HttpServletRequest servletRequest) {
        return Result.ok(authService.register(request, clientIp(servletRequest)), "注册成功");
    }

    @GetMapping("/me")
    public Result<AccountVO> me() {
        return Result.ok(authService.current());
    }

    private String clientIp(HttpServletRequest request) {
        String forwarded = request.getHeader("X-Forwarded-For");
        if (forwarded != null && !forwarded.isBlank()) {
            return forwarded.split(",")[0].trim();
        }
        return request.getRemoteAddr();
    }
}
