package com.shiguang.mall.modules.account.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 登录账号表 sys_account
 */
@Data
@TableName("sys_account")
public class Account {

    @TableId(type = IdType.AUTO)
    private Long id;

    /** 登录账号：邮箱或 11 位手机号 */
    private String account;

    /** BCrypt 哈希，永不返回给前端 */
    private String password;

    private String name;

    /** admin | user */
    private String role;

    private String phone;

    /** 正常 | 已禁用 */
    private String status;

    @TableField("created_at")
    private LocalDateTime createdAt;

    @TableField("updated_at")
    private LocalDateTime updatedAt;
}
