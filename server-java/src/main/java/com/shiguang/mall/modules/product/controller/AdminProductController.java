package com.shiguang.mall.modules.product.controller;

import com.shiguang.mall.common.PageResponse;
import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.product.dto.ProductRequest;
import com.shiguang.mall.modules.product.dto.ProductVO;
import com.shiguang.mall.modules.product.service.ProductAdminService;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

/**
 * 商品管理（管理员）
 */
@RestController
@RequestMapping("/api/admin/products")
@RequiredArgsConstructor
public class AdminProductController {

    private final ProductAdminService productAdminService;

    @GetMapping
    public Result<PageResponse<ProductVO>> page(@RequestParam(required = false) String keyword,
                                                @RequestParam(required = false) Long categoryId,
                                                @RequestParam(required = false) String status,
                                                @RequestParam(required = false) String sort,
                                                @RequestParam(defaultValue = "1") long page,
                                                @RequestParam(defaultValue = "8") long size) {
        return Result.ok(productAdminService.page(keyword, categoryId, status, sort, page, size));
    }

    @GetMapping("/{id}")
    public Result<ProductVO> detail(@PathVariable Long id) {
        return Result.ok(productAdminService.detail(id));
    }

    @PostMapping
    public Result<ProductVO> create(@Valid @RequestBody ProductRequest request) {
        return Result.ok(productAdminService.create(request), "新增商品成功");
    }

    @PutMapping("/{id}")
    public Result<ProductVO> update(@PathVariable Long id, @Valid @RequestBody ProductRequest request) {
        return Result.ok(productAdminService.update(id, request), "商品已保存");
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        productAdminService.delete(id);
        return Result.ok(null, "已删除商品");
    }

    @PatchMapping("/{id}/shelf")
    public Result<ProductVO> toggleShelf(@PathVariable Long id) {
        ProductVO vo = productAdminService.toggleShelf(id);
        return Result.ok(vo, vo.getOffShelf() ? "已下架" : "已上架");
    }

    @PostMapping("/batch/shelf")
    public Result<Map<String, Object>> batchShelf(@RequestBody BatchRequest request) {
        int n = productAdminService.batchShelf(request.ids(), request.offShelf());
        return Result.ok(Map.of("count", n), (request.offShelf() ? "已下架 " : "已上架 ") + n + " 件商品");
    }

    @PostMapping("/batch/delete")
    public Result<Map<String, Object>> batchDelete(@RequestBody BatchRequest request) {
        int n = productAdminService.batchDelete(request.ids());
        return Result.ok(Map.of("count", n), "已删除 " + n + " 件商品");
    }

    /** 批量操作入参 */
    public record BatchRequest(List<Long> ids, boolean offShelf) {
    }
}
