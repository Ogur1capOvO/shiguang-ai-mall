package com.shiguang.mall.modules.auth.dto;

import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 买家自助注册入参（新建买家账号）
 */
@Data
public class RegisterRequest {

    @Pattern(regexp = "^([^\\s@]+@[^\\s@]+\\.[^\\s@]+|1\\d{10})$", message = "账号需为邮箱或 11 位手机号")
    private String account;

    @Size(min = 6, message = "密码至少 6 位")
    private String password;

    private String name;
}
