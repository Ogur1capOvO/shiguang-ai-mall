package com.shiguang.mall.modules.category.service.impl;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.shiguang.mall.common.BizException;
import com.shiguang.mall.modules.category.dto.CategoryRequest;
import com.shiguang.mall.modules.category.dto.CategoryVO;
import com.shiguang.mall.modules.category.entity.Category;
import com.shiguang.mall.modules.category.mapper.CategoryMapper;
import com.shiguang.mall.modules.category.service.CategoryService;
import com.shiguang.mall.modules.product.entity.Product;
import com.shiguang.mall.modules.product.mapper.ProductMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.time.LocalDateTime;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Service
@RequiredArgsConstructor
public class CategoryServiceImpl implements CategoryService {

    private final CategoryMapper categoryMapper;
    private final ProductMapper productMapper;

    @Override
    public List<CategoryVO> list() {
        return build(categoryMapper.selectList(
                Wrappers.<Category>lambdaQuery().orderByAsc(Category::getSortNo).orderByAsc(Category::getId)));
    }

    @Override
    public List<CategoryVO> listEnabled() {
        return build(categoryMapper.selectList(Wrappers.<Category>lambdaQuery()
                .eq(Category::getEnabled, true)
                .orderByAsc(Category::getSortNo)
                .orderByAsc(Category::getId)));
    }

    @Override
    public CategoryVO create(CategoryRequest request) {
        String name = request.getName().trim();
        Long exists = categoryMapper.selectCount(Wrappers.<Category>lambdaQuery().eq(Category::getName, name));
        if (exists != null && exists > 0) {
            throw new BizException(409, "该分类名称已存在");
        }
        Category entity = new Category();
        entity.setName(name);
        entity.setIconText(StringUtils.hasText(request.getIconText()) ? request.getIconText().substring(0, 1) : name.substring(0, 1));
        entity.setColor(StringUtils.hasText(request.getColor()) ? request.getColor() : "c1");
        entity.setSortNo(nextSortNo());
        entity.setEnabled(request.getEnabled() == null || request.getEnabled());
        categoryMapper.insert(entity);
        return CategoryVO.of(categoryMapper.selectById(entity.getId()), 0);
    }

    @Override
    public CategoryVO update(Long id, CategoryRequest request) {
        Category entity = require(id);
        String name = request.getName().trim();
        if (!name.equals(entity.getName())) {
            Long exists = categoryMapper.selectCount(Wrappers.<Category>lambdaQuery().eq(Category::getName, name));
            if (exists != null && exists > 0) {
                throw new BizException(409, "该分类名称已存在");
            }
        }
        entity.setName(name);
        if (StringUtils.hasText(request.getIconText())) {
            entity.setIconText(request.getIconText().substring(0, 1));
        }
        if (StringUtils.hasText(request.getColor())) {
            entity.setColor(request.getColor());
        }
        if (request.getEnabled() != null) {
            entity.setEnabled(request.getEnabled());
        }
        entity.setUpdatedAt(LocalDateTime.now());
        categoryMapper.updateById(entity);
        return CategoryVO.of(entity, countProducts(id));
    }

    @Override
    public void move(Long id, int dir) {
        List<Category> list = categoryMapper.selectList(
                Wrappers.<Category>lambdaQuery().orderByAsc(Category::getSortNo).orderByAsc(Category::getId));
        int index = -1;
        for (int i = 0; i < list.size(); i++) {
            if (list.get(i).getId().equals(id)) {
                index = i;
                break;
            }
        }
        if (index < 0) {
            throw new BizException(404, "分类不存在");
        }
        int target = index + (dir < 0 ? -1 : 1);
        if (target < 0 || target >= list.size()) {
            throw new BizException("已经到头了");
        }
        Category current = list.get(index);
        Category neighbor = list.get(target);
        Integer tmp = current.getSortNo();
        current.setSortNo(neighbor.getSortNo());
        neighbor.setSortNo(tmp);
        categoryMapper.updateById(current);
        categoryMapper.updateById(neighbor);
    }

    @Override
    public void delete(Long id) {
        Category entity = require(id);
        long count = countProducts(id);
        if (count > 0) {
            throw new BizException("「" + entity.getName() + "」下还有 " + count + " 件商品，先移走再删除");
        }
        categoryMapper.deleteById(id);
    }

    @Override
    public void requireExists(Long id) {
        require(id);
    }

    private Category require(Long id) {
        Category entity = categoryMapper.selectById(id);
        if (entity == null) {
            throw new BizException(404, "分类不存在");
        }
        return entity;
    }

    private List<CategoryVO> build(List<Category> categories) {
        Map<Long, Long> counts = countByCategory();
        return categories.stream()
                .map(c -> CategoryVO.of(c, counts.getOrDefault(c.getId(), 0L)))
                .toList();
    }

    /** 一次 group by 拿到每个分类的商品数，避免 N+1 */
    private Map<Long, Long> countByCategory() {
        Map<Long, Long> result = new HashMap<>();
        List<Map<String, Object>> rows = productMapper.selectMaps(
                Wrappers.<Product>query().select("category_id AS categoryId", "COUNT(*) AS cnt").groupBy("category_id"));
        for (Map<String, Object> row : rows) {
            Object cid = row.get("categoryId");
            Object cnt = row.get("cnt");
            if (cid != null && cnt != null) {
                result.put(((Number) cid).longValue(), ((Number) cnt).longValue());
            }
        }
        return result;
    }

    private long countProducts(Long categoryId) {
        Long n = productMapper.selectCount(Wrappers.<Product>lambdaQuery().eq(Product::getCategoryId, categoryId));
        return n == null ? 0 : n;
    }

    private int nextSortNo() {
        Integer max = categoryMapper.selectList(Wrappers.<Category>lambdaQuery().select(Category::getSortNo))
                .stream().map(Category::getSortNo).filter(java.util.Objects::nonNull)
                .max(Integer::compareTo).orElse(0);
        return max + 1;
    }
}
