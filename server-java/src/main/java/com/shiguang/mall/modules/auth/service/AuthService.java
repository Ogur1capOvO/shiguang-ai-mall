package com.shiguang.mall.modules.auth.service;

import com.shiguang.mall.modules.account.dto.AccountVO;
import com.shiguang.mall.modules.auth.dto.LoginRequest;
import com.shiguang.mall.modules.auth.dto.LoginVO;
import com.shiguang.mall.modules.auth.dto.RegisterRequest;

public interface AuthService {

    /** 登录（按 loginAs 校验角色：admin / user）；ip 用于登录日志与失败限流 */
    LoginVO login(LoginRequest request, String ip);

    /** 买家自助注册，成功后直接返回票据 */
    LoginVO register(RegisterRequest request, String ip);

    /** 当前登录账号信息 */
    AccountVO current();
}
