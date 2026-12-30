package com.shiguang.mall.modules.product.dto;

import lombok.Data;

import java.util.List;

/** 规格属性：颜色 / 版本 */
@Data
public class SpecDTO {
    private String name;
    private List<SpecValueDTO> values;
}
