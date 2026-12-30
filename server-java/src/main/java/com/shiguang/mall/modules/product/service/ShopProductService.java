package com.shiguang.mall.modules.product.service;

import com.shiguang.mall.common.PageResponse;
import com.shiguang.mall.modules.product.dto.ProductCardVO;
import com.shiguang.mall.modules.product.dto.ProductDetailResponse;
import com.shiguang.mall.modules.product.dto.ShopFiltersResponse;
import com.shiguang.mall.modules.product.dto.ShopHomeResponse;

import java.util.List;

/**
 * 商城端商品读接口（匿名可访问，只返回在售商品）
 */
public interface ShopProductService {

    ShopHomeResponse home();

    ShopFiltersResponse filters();

    PageResponse<ProductCardVO> page(String keyword, String category, String price, String brand,
                                     String service, String tag, String sort, long pageNo, long size);

    ProductDetailResponse detail(Long id);

    List<ProductCardVO> recommend(int size, Long excludeId);
}
