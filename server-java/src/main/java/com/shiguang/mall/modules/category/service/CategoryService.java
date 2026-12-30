package com.shiguang.mall.modules.category.service;

import com.shiguang.mall.modules.category.dto.CategoryRequest;
import com.shiguang.mall.modules.category.dto.CategoryVO;

import java.util.List;

public interface CategoryService {

    /** 全部分类（带商品数，按 sort_no 升序） */
    List<CategoryVO> list();

    /** 仅启用的分类（商城端用） */
    List<CategoryVO> listEnabled();

    CategoryVO create(CategoryRequest request);

    CategoryVO update(Long id, CategoryRequest request);

    /** dir = -1 上移，1 下移 */
    void move(Long id, int dir);

    /** 删除（分类下还有商品时拒绝） */
    void delete(Long id);

    /** 分类不存在时抛 404 */
    void requireExists(Long id);
}
