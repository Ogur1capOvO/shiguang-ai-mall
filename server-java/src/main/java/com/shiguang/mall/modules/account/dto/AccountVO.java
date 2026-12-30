package com.shiguang.mall.modules.account.dto;

import com.shiguang.mall.modules.account.entity.Account;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 账号出参（不含密码）
 */
@Data
public class AccountVO {

    private Long id;
    private String account;
    private String name;
    private String role;
    private String phone;
    private String status;
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;

    public static AccountVO of(Account entity) {
        AccountVO vo = new AccountVO();
        vo.id = entity.getId();
        vo.account = entity.getAccount();
        vo.name = entity.getName();
        vo.role = entity.getRole();
        vo.phone = entity.getPhone();
        vo.status = entity.getStatus();
        vo.createdAt = entity.getCreatedAt();
        vo.updatedAt = entity.getUpdatedAt();
        return vo;
    }
}
