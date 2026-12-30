package com.shiguang.mall.common;

import lombok.Data;

import java.util.List;
import java.util.Map;

/**
 * 通用分页响应（列表 + 分页信息 + 可选统计）
 */
@Data
public class PageResponse<T> {

    private List<T> list;
    private long total;
    private long page;
    private long size;
    private long pages;
    private Map<String, Long> summary;

    public static <T> PageResponse<T> of(PageResult<T> pageResult) {
        return of(pageResult, null);
    }

    public static <T> PageResponse<T> of(PageResult<T> pageResult, Map<String, Long> summary) {
        PageResponse<T> r = new PageResponse<>();
        r.list = pageResult.getList();
        r.total = pageResult.getTotal();
        r.page = pageResult.getPage();
        r.size = pageResult.getSize();
        r.pages = pageResult.getPages();
        r.summary = summary;
        return r;
    }
}
