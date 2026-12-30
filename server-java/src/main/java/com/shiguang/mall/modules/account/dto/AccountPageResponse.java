package com.shiguang.mall.modules.account.dto;

import com.shiguang.mall.common.PageResult;
import lombok.Data;

import java.util.Map;

/**
 * 账号列表响应：分页数据 + 统计（管理员/买家/已停用数量）
 * 前端 tab 与概览用 summary
 */
@Data
public class AccountPageResponse {

    private Object list;
    private long total;
    private long page;
    private long size;
    private long pages;
    private Map<String, Long> summary;

    public static AccountPageResponse of(PageResult<?> pageResult, Map<String, Long> summary) {
        AccountPageResponse r = new AccountPageResponse();
        r.list = pageResult.getList();
        r.total = pageResult.getTotal();
        r.page = pageResult.getPage();
        r.size = pageResult.getSize();
        r.pages = pageResult.getPages();
        r.summary = summary;
        return r;
    }
}
