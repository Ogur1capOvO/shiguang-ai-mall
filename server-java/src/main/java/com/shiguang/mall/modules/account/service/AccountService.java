package com.shiguang.mall.modules.account.service;

import com.shiguang.mall.modules.account.dto.AccountCreateRequest;
import com.shiguang.mall.modules.account.dto.AccountPageResponse;
import com.shiguang.mall.modules.account.dto.AccountVO;

public interface AccountService {

    /** 分页查询（支持账号/名称/手机号模糊搜索 + 角色筛选） */
    AccountPageResponse page(String keyword, String role, long pageNo, long size);

    /** 管理员新建账号（可建管理员或买家） */
    AccountVO create(AccountCreateRequest request);

    /** 删除账号（不能删自己、不能删掉最后一个管理员） */
    void delete(Long id);

    /** 启用 / 停用（不能停用自己、不能停掉最后一个管理员） */
    AccountVO updateStatus(Long id, String status);
}
