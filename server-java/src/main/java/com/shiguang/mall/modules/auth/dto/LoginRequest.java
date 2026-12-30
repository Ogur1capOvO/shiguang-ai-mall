package com.shiguang.mall.modules.auth.dto;

import jakarta.validation.constraints.NotBlank;
import lombok.Data;

/**
 * 登录入参
 * loginAs：admin（后台）/ user（商城），服务端据此校验角色，避免两端串登
 */
@Data
public class LoginRequest {

    @NotBlank(message = "请输入账号")
    private String account;

    @NotBlank(message = "请输入密码")
    private String password;

    private String loginAs;
}
