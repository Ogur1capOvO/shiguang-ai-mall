package com.shiguang.mall.modules.product.dto;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

/** 规格可选值：label + 相对基础价的加价 */
@Data
@NoArgsConstructor
@AllArgsConstructor
public class SpecValueDTO {
    private String label;
    private Integer delta;
}
