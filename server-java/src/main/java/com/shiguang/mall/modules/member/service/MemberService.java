package com.shiguang.mall.modules.member.service;

import com.shiguang.mall.common.PageResponse;
import com.shiguang.mall.modules.member.dto.MemberVO;

public interface MemberService {

    /** 会员列表：账号 + 会员档案 + 订单聚合（订单数 / 消费额） */
    PageResponse<MemberVO> page(String keyword, String level, long pageNo, long size);

    /** 启用 / 禁用会员账号（复用 sys_account.status） */
    MemberVO toggleStatus(Long accountId);
}
