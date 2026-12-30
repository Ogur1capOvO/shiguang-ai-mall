package com.shiguang.mall.modules.product.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.shiguang.mall.modules.category.entity.Category;
import com.shiguang.mall.modules.category.mapper.CategoryMapper;
import com.shiguang.mall.modules.product.dto.ProductVO;
import com.shiguang.mall.modules.product.dto.SkuDTO;
import com.shiguang.mall.modules.product.dto.SpecDTO;
import com.shiguang.mall.modules.product.dto.SpecValueDTO;
import com.shiguang.mall.modules.product.entity.Product;
import com.shiguang.mall.modules.product.entity.ProductImage;
import com.shiguang.mall.modules.product.entity.ProductSpec;
import com.shiguang.mall.modules.product.entity.Sku;
import com.shiguang.mall.modules.product.mapper.ProductImageMapper;
import com.shiguang.mall.modules.product.mapper.ProductSpecMapper;
import com.shiguang.mall.modules.product.mapper.SkuMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import java.util.Collection;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 商品详情的组装：把图集 / 规格 / SKU / 分类名拼到 VO 上
 * 抽成组件是为了让「后台详情」和「商城详情」共用同一套读逻辑
 */
@Component
@RequiredArgsConstructor
public class ProductAssembler {

    private final ProductImageMapper imageMapper;
    private final ProductSpecMapper specMapper;
    private final SkuMapper skuMapper;
    private final CategoryMapper categoryMapper;
    private final ObjectMapper objectMapper;

    /** 批量取封面，避免列表 N+1 */
    public Map<Long, String> coverMap(Collection<Long> productIds) {
        Map<Long, String> result = new HashMap<>();
        if (productIds == null || productIds.isEmpty()) {
            return result;
        }
        List<ProductImage> images = imageMapper.selectList(
                Wrappers.<ProductImage>lambdaQuery()
                        .in(ProductImage::getProductId, productIds)
                        .orderByAsc(ProductImage::getSortNo));
        for (ProductImage image : images) {
            result.putIfAbsent(image.getProductId(), image.getUrl());
        }
        return result;
    }

    public String cover(Long productId) {
        return coverMap(List.of(productId)).get(productId);
    }

    public List<String> images(Long productId) {
        return imageMapper.selectList(Wrappers.<ProductImage>lambdaQuery()
                        .eq(ProductImage::getProductId, productId)
                        .orderByAsc(ProductImage::getSortNo))
                .stream().map(ProductImage::getUrl).toList();
    }

    public List<SpecDTO> specs(Long productId) {
        return specMapper.selectList(Wrappers.<ProductSpec>lambdaQuery()
                        .eq(ProductSpec::getProductId, productId)
                        .orderByAsc(ProductSpec::getSortNo))
                .stream()
                .map(spec -> {
                    SpecDTO dto = new SpecDTO();
                    dto.setName(spec.getName());
                    dto.setValues(readSpecValues(spec.getValuesJson()));
                    return dto;
                })
                .toList();
    }

    public List<SkuDTO> skus(Long productId) {
        return skuMapper.selectList(Wrappers.<Sku>lambdaQuery()
                        .eq(Sku::getProductId, productId)
                        .orderByAsc(Sku::getId))
                .stream()
                .map(sku -> {
                    SkuDTO dto = new SkuDTO();
                    dto.setSpec(parseSpecKey(sku.getSpecKey()));
                    dto.setPrice(sku.getPrice());
                    dto.setStock(sku.getStock());
                    dto.setEnabled(sku.getEnabled());
                    return dto;
                })
                .toList();
    }

    /** 组装完整商品 VO */
    public ProductVO toVO(Product entity) {
        ProductVO vo = ProductVO.of(entity);
        Category category = categoryMapper.selectById(entity.getCategoryId());
        vo.setCategoryName(category == null ? "" : category.getName());
        List<String> images = images(entity.getId());
        vo.setImages(images);
        vo.setCover(images.isEmpty() ? null : images.get(0));
        vo.setSpecs(specs(entity.getId()));
        vo.setSkus(skus(entity.getId()));
        return vo;
    }

    public List<SpecValueDTO> readSpecValues(String json) {
        if (json == null || json.isBlank()) {
            return List.of();
        }
        try {
            return objectMapper.readValue(json, new TypeReference<List<SpecValueDTO>>() {
            });
        } catch (Exception e) {
            return List.of();
        }
    }

    public String writeSpecValues(List<SpecValueDTO> values) {
        try {
            return objectMapper.writeValueAsString(values);
        } catch (Exception e) {
            return "[]";
        }
    }

    /** 颜色=雾黑;版本=标准版 → {"颜色":"雾黑","版本":"标准版"} */
    public Map<String, String> parseSpecKey(String specKey) {
        Map<String, String> map = new LinkedHashMap<>();
        if (specKey == null || specKey.isBlank() || "默认".equals(specKey)) {
            return map;
        }
        for (String part : specKey.split(";")) {
            int idx = part.indexOf('=');
            if (idx > 0) {
                map.put(part.substring(0, idx), part.substring(idx + 1));
            }
        }
        return map;
    }

    /** {"颜色":"雾黑","版本":"标准版"} → 颜色=雾黑;版本=标准版（按 key 排序，保证唯一） */
    public String buildSpecKey(Map<String, String> spec) {
        if (spec == null || spec.isEmpty()) {
            return "默认";
        }
        return spec.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .map(e -> e.getKey() + "=" + e.getValue())
                .reduce((a, b) -> a + ";" + b)
                .orElse("默认");
    }
    /**
     * 按商品自身的规格顺序格式化规格组合（颜色在前、版本在后），
     * 避免内部 key（按字段名排序）直接暴露给用户
     */
    public String formatSpec(Long productId, String specKey) {
        Map<String, String> map = parseSpecKey(specKey);
        if (map.isEmpty()) {
            return "默认规格";
        }
        List<String> ordered = specs(productId).stream().map(SpecDTO::getName).toList();
        List<String> parts = new java.util.ArrayList<>();
        for (String name : ordered) {
            if (map.containsKey(name)) {
                parts.add(name + "：" + map.get(name));
            }
        }
        map.forEach((k, v) -> {
            if (!ordered.contains(k)) {
                parts.add(k + "：" + v);
            }
        });
        return parts.isEmpty() ? specKey : String.join(" / ", parts);
    }
}