package com.shiguang.mall.modules.category.dto;

import com.shiguang.mall.modules.category.entity.Category;
import lombok.Data;

/**
 * 分类出参（含该分类下的商品数）
 */
@Data
public class CategoryVO {

    private Long id;
    private String name;
    private String iconText;
    private String color;
    private Integer sortNo;
    private Boolean enabled;
    private long productCount;

    public static CategoryVO of(Category entity, long productCount) {
        CategoryVO vo = new CategoryVO();
        vo.id = entity.getId();
        vo.name = entity.getName();
        vo.iconText = entity.getIconText();
        vo.color = entity.getColor();
        vo.sortNo = entity.getSortNo();
        vo.enabled = entity.getEnabled();
        vo.productCount = productCount;
        return vo;
    }
}
