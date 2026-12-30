package com.shiguang.mall.modules.product.service.impl;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.shiguang.mall.common.BizException;
import com.shiguang.mall.common.PageResponse;
import com.shiguang.mall.common.PageResult;
import com.shiguang.mall.modules.category.dto.CategoryVO;
import com.shiguang.mall.modules.category.entity.Category;
import com.shiguang.mall.modules.category.mapper.CategoryMapper;
import com.shiguang.mall.modules.category.service.CategoryService;
import com.shiguang.mall.modules.coupon.service.CouponService;
import com.shiguang.mall.modules.product.dto.ProductCardVO;
import com.shiguang.mall.modules.product.dto.ProductDetailResponse;
import com.shiguang.mall.modules.product.dto.ProductVO;
import com.shiguang.mall.modules.product.dto.ShopFiltersResponse;
import com.shiguang.mall.modules.product.dto.ShopHomeResponse;
import com.shiguang.mall.modules.product.entity.Product;
import com.shiguang.mall.modules.product.mapper.ProductMapper;
import com.shiguang.mall.modules.product.service.ProductAssembler;
import com.shiguang.mall.modules.product.service.ShopProductService;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

@Service
@RequiredArgsConstructor
public class ShopProductServiceImpl implements ShopProductService {

    private static final List<Map<String, String>> PRICE_RANGES = List.of(
            Map.of("label", "¥0 - ¥199", "value", "0-199"),
            Map.of("label", "¥200 - ¥499", "value", "200-499"),
            Map.of("label", "¥500 - ¥999", "value", "500-999"),
            Map.of("label", "¥1000 以上", "value", "1000-")
    );

    private final ProductMapper productMapper;
    private final CategoryMapper categoryMapper;
    private final CategoryService categoryService;
    private final ProductAssembler assembler;
    private final CouponService couponService;

    @Override
    public ShopHomeResponse home() {
        ShopHomeResponse response = new ShopHomeResponse();
        response.setCategories(categoryService.listEnabled());
        // 热销：有货 + 按销量
        response.setHot(cards(onSale().gt(Product::getStock, 0)
                .orderByDesc(Product::getSales)
                .last("LIMIT 8")));
        // 限时特惠：带「特价」角标的商品；不足 4 件时用低价商品补齐
        List<ProductCardVO> deals = new ArrayList<>(cards(onSale().gt(Product::getStock, 0)
                .like(Product::getTags, "特价")
                .orderByDesc(Product::getSales)
                .last("LIMIT 4")));
        if (deals.size() < 4) {
            Set<Long> picked = deals.stream().map(ProductCardVO::getId).collect(java.util.stream.Collectors.toSet());
            List<Product> filler = productMapper.selectList(onSale().gt(Product::getStock, 0)
                    .orderByAsc(Product::getPrice)
                    .last("LIMIT 8"));
            for (ProductCardVO card : cardsOf(filler)) {
                if (deals.size() >= 4) {
                    break;
                }
                if (!picked.contains(card.getId())) {
                    deals.add(card);
                }
            }
        }
        response.setDeals(deals);
        // 新品首发：按 id 倒序
        response.setFresh(cards(onSale().gt(Product::getStock, 0)
                .orderByDesc(Product::getId)
                .last("LIMIT 4")));
        // 可领优惠券
        response.setCoupons(couponService.listActive());
        return response;
    }

    @Override
    public ShopFiltersResponse filters() {
        ShopFiltersResponse response = new ShopFiltersResponse();

        List<Map<String, Object>> categories = new ArrayList<>();
        for (CategoryVO category : categoryService.listEnabled()) {
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("id", category.getId());
            item.put("name", category.getName());
            item.put("iconText", category.getIconText());
            item.put("color", category.getColor());
            categories.add(item);
        }
        response.setCategories(categories);

        // 数据量小，直接在内存里去重；后续商品多了改成 GROUP BY
        List<Product> all = productMapper.selectList(onSale());
        Set<String> brands = new LinkedHashSet<>();
        Set<String> services = new LinkedHashSet<>();
        for (Product product : all) {
            if (StringUtils.hasText(product.getBrand())) {
                brands.add(product.getBrand().trim());
            }
            if (StringUtils.hasText(product.getServices())) {
                for (String service : product.getServices().split(",")) {
                    if (StringUtils.hasText(service)) {
                        services.add(service.trim());
                    }
                }
            }
        }
        response.setBrands(new ArrayList<>(brands));
        response.setServices(new ArrayList<>(services));
        response.setPriceRanges(PRICE_RANGES);
        return response;
    }

    @Override
    public PageResponse<ProductCardVO> page(String keyword, String category, String price, String brand,
                                            String service, String tag, String sort, long pageNo, long size) {
        var query = onSale();

        if (StringUtils.hasText(keyword)) {
            String kw = keyword.trim();
            query.and(w -> w.like(Product::getName, kw)
                    .or().like(Product::getSubtitle, kw)
                    .or().like(Product::getBrand, kw)
                    .or().like(Product::getSku, kw));
        }
        if (StringUtils.hasText(category) && !"全部商品".equals(category)) {
            Category target = categoryMapper.selectOne(
                    Wrappers.<Category>lambdaQuery().eq(Category::getName, category.trim()).last("LIMIT 1"));
            if (target == null) {
                // 分类不存在 → 空结果（前端展示空态）
                PageResult<ProductCardVO> empty = new PageResult<>();
                empty.setList(List.of());
                empty.setTotal(0);
                empty.setPage(1);
                empty.setSize(Math.max(1, size));
                empty.setPages(1);
                return PageResponse.of(empty);
            }
            query.eq(Product::getCategoryId, target.getId());
        }
        if (StringUtils.hasText(price)) {
            String[] range = price.split("-", -1);
            BigDecimal low = new BigDecimal(range[0]);
            query.ge(Product::getPrice, low);
            if (range.length > 1 && StringUtils.hasText(range[1])) {
                query.le(Product::getPrice, new BigDecimal(range[1]));
            }
        }
        if (StringUtils.hasText(brand)) {
            query.eq(Product::getBrand, brand.trim());
        }
        if (StringUtils.hasText(service)) {
            query.like(Product::getServices, service.trim());
        }
        if (StringUtils.hasText(tag)) {
            query.like(Product::getTags, tag.trim());
        }
        switch (sort == null ? "" : sort) {
            case "price-asc" -> query.orderByAsc(Product::getPrice);
            case "price-desc" -> query.orderByDesc(Product::getPrice);
            case "new" -> query.orderByDesc(Product::getId);
            case "random" -> query.last("ORDER BY RAND()");
            case "sales", "all", "" -> query.orderByDesc(Product::getSales);
            default -> query.orderByDesc(Product::getSales);
        }

        Page<Product> page = productMapper.selectPage(new Page<>(Math.max(1, pageNo), Math.min(50, Math.max(1, size))), query);
        Map<Long, String> covers = assembler.coverMap(page.getRecords().stream().map(Product::getId).toList());
        PageResult<ProductCardVO> pageResult = PageResult.<Product, ProductCardVO>of(page, p -> ProductCardVO.of(p, covers.get(p.getId())));
        return PageResponse.of(pageResult);
    }

    @Override
    public ProductDetailResponse detail(Long id) {
        Product product = productMapper.selectById(id);
        // 已下架的商品仍然允许打开详情页（前端会显示「商品已下架」且不可购买），只有不存在才 404
        if (product == null) {
            throw new BizException(404, "商品不存在或已下架");
        }
        ProductVO vo = assembler.toVO(product);

        List<Product> similar = productMapper.selectList(onSale()
                .eq(Product::getCategoryId, product.getCategoryId())
                .ne(Product::getId, id)
                .gt(Product::getStock, 0)
                .orderByDesc(Product::getSales)
                .last("LIMIT 4"));
        if (similar.isEmpty()) {
            similar = productMapper.selectList(onSale()
                    .ne(Product::getId, id)
                    .gt(Product::getStock, 0)
                    .orderByDesc(Product::getSales)
                    .last("LIMIT 4"));
        }

        ProductDetailResponse response = new ProductDetailResponse();
        response.setProduct(vo);
        response.setRecommend(cardsOf(similar));
        return response;
    }

    @Override
    public List<ProductCardVO> recommend(int size, Long excludeId) {
        var query = onSale().gt(Product::getStock, 0).orderByDesc(Product::getSales).last("LIMIT " + Math.max(1, Math.min(20, size)));
        if (excludeId != null) {
            query.ne(Product::getId, excludeId);
        }
        return cards(query);
    }

    /* ---------------- 内部方法 ---------------- */

    private com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper<Product> onSale() {
        return Wrappers.<Product>lambdaQuery().eq(Product::getOffShelf, false);
    }

    private List<ProductCardVO> cards(com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper<Product> query) {
        return cardsOf(productMapper.selectList(query));
    }

    private List<ProductCardVO> cardsOf(List<Product> products) {
        if (products.isEmpty()) {
            return List.of();
        }
        Map<Long, String> covers = assembler.coverMap(products.stream().map(Product::getId).toList());
        return products.stream().map(p -> ProductCardVO.of(p, covers.get(p.getId()))).toList();
    }
}
