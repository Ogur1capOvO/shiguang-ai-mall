package com.shiguang.mall.modules.product.service;

import com.shiguang.mall.common.PageResponse;
import com.shiguang.mall.modules.product.dto.ProductRequest;
import com.shiguang.mall.modules.product.dto.ProductVO;

import java.util.List;

public interface ProductAdminService {

    PageResponse<ProductVO> page(String keyword, Long categoryId, String status, String sort, long pageNo, long size);

    ProductVO detail(Long id);

    ProductVO create(ProductRequest request);

    ProductVO update(Long id, ProductRequest request);

    void delete(Long id);

    ProductVO toggleShelf(Long id);

    int batchShelf(List<Long> ids, boolean offShelf);

    int batchDelete(List<Long> ids);
}
