package com.shiguang.mall.modules.cart.service;

import com.shiguang.mall.modules.cart.dto.CartAddRequest;
import com.shiguang.mall.modules.cart.dto.CartItemVO;
import com.shiguang.mall.modules.cart.dto.CartMergeRequest;

import java.util.List;

public interface CartService {

    List<CartItemVO> list(Long accountId);

    CartItemVO add(Long accountId, CartAddRequest request);

    CartItemVO update(Long accountId, Long id, Integer qty, Boolean checked);

    void remove(Long accountId, Long id);

    int removeChecked(Long accountId);

    /** 全选/反选所有有效行 */
    int checkAll(Long accountId, boolean checked);

    /** 把本地（未登录时加的）购物车合并进账号购物车 */
    int merge(Long accountId, CartMergeRequest request);
}
