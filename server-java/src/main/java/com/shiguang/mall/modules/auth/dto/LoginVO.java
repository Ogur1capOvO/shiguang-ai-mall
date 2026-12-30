package com.shiguang.mall.modules.auth.dto;

import com.shiguang.mall.modules.account.dto.AccountVO;
import lombok.AllArgsConstructor;
import lombok.Data;

/**
 * 登录/注册成功的返回：票据 + 有效期 + 账号信息
 */
@Data
@AllArgsConstructor
public class LoginVO {

    private String token;
    private long expiresIn;
    private AccountVO user;
}
