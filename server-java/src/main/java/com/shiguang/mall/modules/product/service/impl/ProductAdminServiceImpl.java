package com.shiguang.mall.modules.product.service.impl;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.shiguang.mall.common.BizException;
import com.shiguang.mall.common.PageResponse;
import com.shiguang.mall.common.PageResult;
import com.shiguang.mall.modules.category.service.CategoryService;
import com.shiguang.mall.modules.product.dto.ProductRequest;
import com.shiguang.mall.modules.product.dto.ProductVO;
import com.shiguang.mall.modules.product.dto.SkuDTO;
import com.shiguang.mall.modules.product.dto.SpecDTO;
import com.shiguang.mall.modules.product.entity.Product;
import com.shiguang.mall.modules.product.entity.ProductImage;
import com.shiguang.mall.modules.product.entity.ProductSpec;
import com.shiguang.mall.modules.product.entity.Sku;
import com.shiguang.mall.modules.product.mapper.ProductImageMapper;
import com.shiguang.mall.modules.product.mapper.ProductMapper;
import com.shiguang.mall.modules.product.mapper.ProductSpecMapper;
import com.shiguang.mall.modules.product.mapper.SkuMapper;
import com.shiguang.mall.modules.product.service.ProductAdminService;
import com.shiguang.mall.modules.product.service.ProductAssembler;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
@RequiredArgsConstructor
public class ProductAdminServiceImpl implements ProductAdminService {

    private static final DateTimeFormatter SKU_STAMP = DateTimeFormatter.ofPattern("yyyyMMddHHmmss");

    private final ProductMapper productMapper;
    private final ProductImageMapper imageMapper;
    private final ProductSpecMapper specMapper;
    private final SkuMapper skuMapper;
    private final CategoryService categoryService;
    private final ProductAssembler assembler;

    @Override
    public PageResponse<ProductVO> page(String keyword, Long categoryId, String status, String sort, long pageNo, long size) {
        var query = Wrappers.<Product>lambdaQuery();
        if (StringUtils.hasText(keyword)) {
            String kw = keyword.trim();
            query.and(w -> w.like(Product::getName, kw).or().like(Product::getSku, kw).or().like(Product::getBrand, kw));
        }
        if (categoryId != null) {
            query.eq(Product::getCategoryId, categoryId);
        }
        if (StringUtils.hasText(status)) {
            switch (status) {
                case "已下架" -> query.eq(Product::getOffShelf, true);
                case "缺货" -> query.eq(Product::getOffShelf, false).le(Product::getStock, 0);
                case "低库存" -> query.eq(Product::getOffShelf, false).gt(Product::getStock, 0).lt(Product::getStock, 100);
                case "在售" -> query.eq(Product::getOffShelf, false).ge(Product::getStock, 100);
                default -> {
                }
            }
        }
        switch (sort == null ? "" : sort) {
            case "sales" -> query.orderByDesc(Product::getSales);
            case "price" -> query.orderByDesc(Product::getPrice);
            case "stock" -> query.orderByAsc(Product::getStock);
            default -> query.orderByAsc(Product::getId);
        }

        Page<Product> page = productMapper.selectPage(new Page<>(Math.max(1, pageNo), Math.min(50, Math.max(1, size))), query);
        PageResult<ProductVO> pageResult = PageResult.of(page, assembler::toVO);

        Map<String, Long> summary = new LinkedHashMap<>();
        summary.put("total", count(Wrappers.<Product>lambdaQuery()));
        summary.put("onSale", count(Wrappers.<Product>lambdaQuery().eq(Product::getOffShelf, false)));
        summary.put("outOfStock", count(Wrappers.<Product>lambdaQuery().le(Product::getStock, 0)));
        return PageResponse.of(pageResult, summary);
    }

    @Override
    public ProductVO detail(Long id) {
        return assembler.toVO(require(id));
    }

    @Override
    @Transactional
    public ProductVO create(ProductRequest request) {
        categoryService.requireExists(request.getCategoryId());
        Product entity = new Product();
        apply(entity, request);
        if (!StringUtils.hasText(entity.getSku())) {
            entity.setSku("SG-" + LocalDateTime.now().format(SKU_STAMP));
        }
        Long exists = productMapper.selectCount(Wrappers.<Product>lambdaQuery().eq(Product::getSku, entity.getSku()));
        if (exists != null && exists > 0) {
            throw new BizException(409, "SKU 编码已存在");
        }
        entity.setSales(0);
        entity.setStock(request.getStock() == null ? 0 : request.getStock());
        productMapper.insert(entity);

        saveChildren(entity, request);
        recalcPriceAndStock(entity);
        productMapper.updateById(entity);
        return assembler.toVO(productMapper.selectById(entity.getId()));
    }

    @Override
    @Transactional
    public ProductVO update(Long id, ProductRequest request) {
        Product entity = require(id);
        categoryService.requireExists(request.getCategoryId());
        apply(entity, request);
        if (!StringUtils.hasText(entity.getSku())) {
            entity.setSku("SG-" + LocalDateTime.now().format(SKU_STAMP));
        }
        entity.setUpdatedAt(LocalDateTime.now());
        productMapper.updateById(entity);

        saveChildren(entity, request);
        recalcPriceAndStock(entity);
        productMapper.updateById(entity);
        return assembler.toVO(productMapper.selectById(entity.getId()));
    }

    @Override
    @Transactional
    public void delete(Long id) {
        require(id);
        removeChildren(id);
        productMapper.deleteById(id);
    }

    @Override
    public ProductVO toggleShelf(Long id) {
        Product entity = require(id);
        entity.setOffShelf(!Boolean.TRUE.equals(entity.getOffShelf()));
        entity.setUpdatedAt(LocalDateTime.now());
        productMapper.updateById(entity);
        return assembler.toVO(productMapper.selectById(id));
    }

    @Override
    @Transactional
    public int batchShelf(List<Long> ids, boolean offShelf) {
        if (ids == null || ids.isEmpty()) {
            throw new BizException("请先选择商品");
        }
        return productMapper.update(null, Wrappers.<Product>lambdaUpdate()
                .in(Product::getId, ids)
                .set(Product::getOffShelf, offShelf)
                .set(Product::getUpdatedAt, LocalDateTime.now()));
    }

    @Override
    @Transactional
    public int batchDelete(List<Long> ids) {
        if (ids == null || ids.isEmpty()) {
            throw new BizException("请先选择商品");
        }
        ids.forEach(this::removeChildren);
        return productMapper.deleteBatchIds(ids);
    }

    /* ---------------- 内部方法 ---------------- */

    private Product require(Long id) {
        Product entity = productMapper.selectById(id);
        if (entity == null) {
            throw new BizException(404, "商品不存在");
        }
        return entity;
    }

    private void apply(Product entity, ProductRequest request) {
        entity.setSku(request.getSku() == null ? null : request.getSku().trim());
        entity.setName(request.getName().trim());
        entity.setSubtitle(request.getSubtitle());
        entity.setBrand(request.getBrand());
        entity.setCategoryId(request.getCategoryId());
        entity.setPrice(request.getPrice());
        entity.setMarketPrice(request.getMarketPrice() == null ? request.getPrice() : request.getMarketPrice());
        entity.setOffShelf(request.getOffShelf() != null && request.getOffShelf());
        entity.setTags(csv(request.getTags()));
        entity.setServices(csv(request.getServices()));
        entity.setDescription(request.getDescription());
        if (entity.getStock() == null) {
            entity.setStock(request.getStock() == null ? 0 : request.getStock());
        }
    }

    /** 图集 / 规格 / SKU 全量替换（简单可靠，商品更新频率远低于读取） */
    private void saveChildren(Product product, ProductRequest request) {
        Long productId = product.getId();
        removeChildren(productId);

        List<String> images = request.getImages();
        if (images != null) {
            int sort = 0;
            for (String url : images) {
                if (!StringUtils.hasText(url)) {
                    continue;
                }
                ProductImage image = new ProductImage();
                image.setProductId(productId);
                image.setUrl(url.trim());
                image.setSortNo(sort++);
                imageMapper.insert(image);
            }
        }

        List<SpecDTO> specs = request.getSpecs();
        if (specs != null) {
            int sort = 0;
            for (SpecDTO spec : specs) {
                if (!StringUtils.hasText(spec.getName())) {
                    continue;
                }
                ProductSpec entity = new ProductSpec();
                entity.setProductId(productId);
                entity.setName(spec.getName().trim());
                entity.setValuesJson(assembler.writeSpecValues(spec.getValues() == null ? List.of() : spec.getValues()));
                entity.setSortNo(sort++);
                specMapper.insert(entity);
            }
        }

        List<SkuDTO> skus = request.getSkus();
        if (skus != null && !skus.isEmpty()) {
            for (SkuDTO dto : skus) {
                Sku entity = new Sku();
                entity.setProductId(productId);
                entity.setSpecKey(assembler.buildSpecKey(dto.getSpec()));
                entity.setPrice(dto.getPrice() == null ? product.getPrice() : dto.getPrice());
                entity.setStock(dto.getStock() == null ? 0 : dto.getStock());
                entity.setEnabled(dto.getEnabled() == null || dto.getEnabled());
                skuMapper.insert(entity);
            }
        } else {
            Sku entity = new Sku();
            entity.setProductId(productId);
            entity.setSpecKey("默认");
            entity.setPrice(product.getPrice());
            entity.setStock(product.getStock() == null ? 0 : product.getStock());
            entity.setEnabled(true);
            skuMapper.insert(entity);
        }
    }

    private void removeChildren(Long productId) {
        imageMapper.delete(Wrappers.<ProductImage>lambdaQuery().eq(ProductImage::getProductId, productId));
        specMapper.delete(Wrappers.<ProductSpec>lambdaQuery().eq(ProductSpec::getProductId, productId));
        skuMapper.delete(Wrappers.<Sku>lambdaQuery().eq(Sku::getProductId, productId));
    }

    /** 库存取各 SKU 之和，售价取最低 SKU 价 */
    private void recalcPriceAndStock(Product product) {
        List<Sku> skus = skuMapper.selectList(Wrappers.<Sku>lambdaQuery().eq(Sku::getProductId, product.getId()));
        if (skus.isEmpty()) {
            return;
        }
        int stock = skus.stream().mapToInt(s -> s.getStock() == null ? 0 : s.getStock()).sum();
        BigDecimal minPrice = skus.stream()
                .map(Sku::getPrice)
                .filter(p -> p != null && p.compareTo(BigDecimal.ZERO) > 0)
                .min(BigDecimal::compareTo)
                .orElse(product.getPrice());
        product.setStock(stock);
        product.setPrice(minPrice);
        if (product.getMarketPrice() == null || product.getMarketPrice().compareTo(minPrice) < 0) {
            product.setMarketPrice(minPrice);
        }
    }

    private long count(com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper<Product> wrapper) {
        Long n = productMapper.selectCount(wrapper);
        return n == null ? 0 : n;
    }

    private String csv(List<String> values) {
        if (values == null || values.isEmpty()) {
            return null;
        }
        String joined = values.stream().filter(StringUtils::hasText).map(String::trim).reduce((a, b) -> a + "," + b).orElse(null);
        return joined;
    }
}
