package com.shiguang.mall.modules.account.dto;

import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 管理员新建账号入参
 */
@Data
public class AccountCreateRequest {

    @Pattern(regexp = "^([^\\s@]+@[^\\s@]+\\.[^\\s@]+|1\\d{10})$", message = "账号需为邮箱或 11 位手机号")
    private String account;

    @Size(min = 6, message = "密码至少 6 位")
    private String password;

    private String name;

    @Pattern(regexp = "^(admin|user)$", message = "请选择账号角色")
    private String role;

    private String phone;
}
