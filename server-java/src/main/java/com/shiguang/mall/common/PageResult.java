package com.shiguang.mall.common;

import com.baomidou.mybatisplus.core.metadata.IPage;
import lombok.Data;

import java.util.List;
import java.util.function.Function;

/**
 * 分页响应：与前端约定 { list, total, page, size, pages }
 */
@Data
public class PageResult<T> {

    private List<T> list;
    private long total;
    private long page;
    private long size;
    private long pages;

    public static <T> PageResult<T> of(IPage<T> page) {
        PageResult<T> r = new PageResult<>();
        r.list = page.getRecords();
        r.total = page.getTotal();
        r.page = page.getCurrent();
        r.size = page.getSize();
        r.pages = Math.max(1, page.getPages());
        return r;
    }

    /** 把分页里的 entity 转成 VO */
    public static <E, T> PageResult<T> of(IPage<E> page, Function<E, T> mapper) {
        PageResult<T> r = new PageResult<>();
        r.list = page.getRecords().stream().map(mapper).toList();
        r.total = page.getTotal();
        r.page = page.getCurrent();
        r.size = page.getSize();
        r.pages = Math.max(1, page.getPages());
        return r;
    }
}
