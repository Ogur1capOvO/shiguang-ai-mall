package com.shiguang.mall.modules.member.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

/**
 * 会员档案（与 sys_account 一对一）
 */
@Data
@TableName("sp_member")
public class Member {

    @TableId(type = IdType.AUTO)
    private Long id;

    private Long accountId;

    /** 普通会员 / 白银会员 / 黄金会员 / 钻石会员 */
    private String level;

    private Integer growth;

    private Integer collect;

    private Integer footprint;

    private Integer points;

    private Integer addresses;

    private LocalDateTime createdAt;
}
