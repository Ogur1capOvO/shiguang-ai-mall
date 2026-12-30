package com.shiguang.mall.modules.category.controller;

import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.category.dto.CategoryRequest;
import com.shiguang.mall.modules.category.dto.CategoryVO;
import com.shiguang.mall.modules.category.service.CategoryService;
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
 * 分类管理（管理员）
 */
@RestController
@RequestMapping("/api/admin/categories")
@RequiredArgsConstructor
public class AdminCategoryController {

    private final CategoryService categoryService;

    @GetMapping
    public Result<Map<String, Object>> list() {
        List<CategoryVO> list = categoryService.list();
        long enabled = list.stream().filter(c -> Boolean.TRUE.equals(c.getEnabled())).count();
        long products = list.stream().mapToLong(CategoryVO::getProductCount).sum();
        return Result.ok(Map.of(
                "list", list,
                "summary", Map.of("total", list.size(), "enabled", enabled, "products", products)
        ));
    }

    @PostMapping
    public Result<CategoryVO> create(@Valid @RequestBody CategoryRequest request) {
        return Result.ok(categoryService.create(request), "分类已创建");
    }

    @PutMapping("/{id}")
    public Result<CategoryVO> update(@PathVariable Long id, @Valid @RequestBody CategoryRequest request) {
        return Result.ok(categoryService.update(id, request), "分类已保存");
    }

    @PatchMapping("/{id}/move")
    public Result<Void> move(@PathVariable Long id, @RequestParam(defaultValue = "-1") int dir) {
        categoryService.move(id, dir);
        return Result.ok(null, dir < 0 ? "已上移" : "已下移");
    }

    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable Long id) {
        categoryService.delete(id);
        return Result.ok(null, "分类已删除");
    }
}
