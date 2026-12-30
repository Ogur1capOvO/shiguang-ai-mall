package com.shiguang.mall.modules.member.dto;

import lombok.Data;

/** 会员列表行：账号信息 + 会员档案 + 订单聚合 */
@Data
public class MemberVO {

    private Long id;
    private Long accountId;
    private String name;
    private String phone;
    private String avatar;
    private String level;
    private Integer growth;
    private String status;
    private Long orderCount;
    private java.math.BigDecimal spent;
    private String createdAt;
}
