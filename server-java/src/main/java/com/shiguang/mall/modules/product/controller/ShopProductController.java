package com.shiguang.mall.modules.product.controller;

import com.shiguang.mall.common.PageResponse;
import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.product.dto.ProductCardVO;
import com.shiguang.mall.modules.product.dto.ProductDetailResponse;
import com.shiguang.mall.modules.product.dto.ShopFiltersResponse;
import com.shiguang.mall.modules.product.dto.ShopHomeResponse;
import com.shiguang.mall.modules.product.service.ShopProductService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

/**
 * 商城端商品读接口（匿名可访问，仅返回在售商品）
 */
@RestController
@RequestMapping("/api/shop")
@RequiredArgsConstructor
public class ShopProductController {

    private final ShopProductService shopProductService;

    @GetMapping("/home")
    public Result<ShopHomeResponse> home() {
        return Result.ok(shopProductService.home());
    }

    @GetMapping("/filters")
    public Result<ShopFiltersResponse> filters() {
        return Result.ok(shopProductService.filters());
    }

    @GetMapping("/products")
    public Result<PageResponse<ProductCardVO>> page(@RequestParam(required = false) String keyword,
                                                    @RequestParam(required = false) String category,
                                                    @RequestParam(required = false) String price,
                                                    @RequestParam(required = false) String brand,
                                                    @RequestParam(required = false) String service,
                                                    @RequestParam(required = false) String tag,
                                                    @RequestParam(required = false) String sort,
                                                    @RequestParam(defaultValue = "1") long page,
                                                    @RequestParam(defaultValue = "8") long size) {
        return Result.ok(shopProductService.page(keyword, category, price, brand, service, tag, sort, page, size));
    }

    @GetMapping("/products/recommend")
    public Result<List<ProductCardVO>> recommend(@RequestParam(defaultValue = "4") int size,
                                                 @RequestParam(required = false) Long excludeId) {
        return Result.ok(shopProductService.recommend(size, excludeId));
    }

    @GetMapping("/products/{id}")
    public Result<ProductDetailResponse> detail(@PathVariable Long id) {
        return Result.ok(shopProductService.detail(id));
    }
}
