package com.shiguang.mall.modules.cart.dto;

import lombok.Data;

import java.util.List;

/** 合并本地购物车（未登录时加购，登录后同步） */
@Data
public class CartMergeRequest {

    private List<CartAddRequest> items;
}
