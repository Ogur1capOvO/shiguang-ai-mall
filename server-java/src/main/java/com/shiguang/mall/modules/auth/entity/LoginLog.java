package com.shiguang.mall.modules.auth.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 登录日志（用于风控：统计失败次数、排查异常登录）
 */
@Data
@TableName("sys_login_log")
public class LoginLog {

    @TableId(type = IdType.AUTO)
    private Long id;

    private String account;

    private Boolean ok;

    private String message;

    private String ip;

    @TableField("created_at")
    private LocalDateTime createdAt;
}
