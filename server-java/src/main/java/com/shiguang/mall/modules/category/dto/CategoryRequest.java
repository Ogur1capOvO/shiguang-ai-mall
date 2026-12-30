package com.shiguang.mall.modules.category.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 分类新增/编辑入参
 */
@Data
public class CategoryRequest {

    @NotBlank(message = "请填写分类名称")
    @Size(max = 64, message = "分类名称过长")
    private String name;

    /** 图标文字，留空取名称首字 */
    @Size(max = 8, message = "图标文字最多 1 个字")
    private String iconText;

    private String color;

    private Boolean enabled;
}
