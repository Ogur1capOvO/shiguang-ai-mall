package com.shiguang.mall.modules.cart.service.impl;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.shiguang.mall.common.BizException;
import com.shiguang.mall.modules.cart.dto.CartAddRequest;
import com.shiguang.mall.modules.cart.dto.CartItemVO;
import com.shiguang.mall.modules.cart.dto.CartMergeRequest;
import com.shiguang.mall.modules.cart.entity.CartItem;
import com.shiguang.mall.modules.cart.mapper.CartItemMapper;
import com.shiguang.mall.modules.cart.service.CartService;
import com.shiguang.mall.modules.product.entity.Product;
import com.shiguang.mall.modules.product.entity.Sku;
import com.shiguang.mall.modules.product.mapper.ProductMapper;
import com.shiguang.mall.modules.product.mapper.SkuMapper;
import com.shiguang.mall.modules.product.service.ProductAssembler;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
@RequiredArgsConstructor
public class CartServiceImpl implements CartService {

    private final CartItemMapper cartMapper;
    private final ProductMapper productMapper;
    private final SkuMapper skuMapper;
    private final ProductAssembler assembler;

    @Override
    public List<CartItemVO> list(Long accountId) {
        List<CartItem> rows = cartMapper.selectList(Wrappers.<CartItem>lambdaQuery()
                .eq(CartItem::getAccountId, accountId)
                .orderByDesc(CartItem::getId));
        if (rows.isEmpty()) {
            return List.of();
        }

        Map<Long, Product> products = new LinkedHashMap<>();
        productMapper.selectBatchIds(rows.stream().map(CartItem::getProductId).distinct().toList())
                .forEach(p -> products.put(p.getId(), p));
        Map<Long, Sku> skus = new LinkedHashMap<>();
        skuMapper.selectBatchIds(rows.stream().map(CartItem::getSkuId).distinct().toList())
                .forEach(s -> skus.put(s.getId(), s));
        Map<Long, String> covers = assembler.coverMap(products.keySet());

        List<CartItemVO> result = new ArrayList<>();
        for (CartItem row : rows) {
            result.add(toVO(row, products.get(row.getProductId()), skus.get(row.getSkuId()),
                    covers.get(row.getProductId())));
        }
        return result;
    }

    @Override
    public CartItemVO add(Long accountId, CartAddRequest request) {
        Product product = productMapper.selectById(request.getProductId());
        if (product == null || Boolean.TRUE.equals(product.getOffShelf())) {
            throw new BizException("商品不存在或已下架");
        }
        Sku sku = resolveSku(request);
        if (sku == null) {
            throw new BizException("该规格暂不可售");
        }
        int qty = request.getQty() == null || request.getQty() < 1 ? 1 : request.getQty();

        CartItem exist = cartMapper.selectOne(Wrappers.<CartItem>lambdaQuery()
                .eq(CartItem::getAccountId, accountId)
                .eq(CartItem::getSkuId, sku.getId())
                .last("LIMIT 1"));
        if (exist != null) {
            exist.setQty(Math.min(99, (exist.getQty() == null ? 0 : exist.getQty()) + qty));
            exist.setChecked(true);
            exist.setUpdatedAt(LocalDateTime.now());
            cartMapper.updateById(exist);
            return toVO(exist, product, sku, assembler.cover(product.getId()));
        }

        CartItem row = new CartItem();
        row.setAccountId(accountId);
        row.setProductId(product.getId());
        row.setSkuId(sku.getId());
        row.setSpecKey(sku.getSpecKey());
        row.setQty(Math.min(99, qty));
        row.setChecked(true);
        cartMapper.insert(row);
        return toVO(row, product, sku, assembler.cover(product.getId()));
    }

    @Override
    public CartItemVO update(Long accountId, Long id, Integer qty, Boolean checked) {
        CartItem row = requireOwn(accountId, id);
        if (qty != null) {
            row.setQty(Math.max(1, Math.min(99, qty)));
        }
        if (checked != null && !invalid(row)) {
            row.setChecked(checked);
        }
        row.setUpdatedAt(LocalDateTime.now());
        cartMapper.updateById(row);
        Product product = productMapper.selectById(row.getProductId());
        Sku sku = skuMapper.selectById(row.getSkuId());
        return toVO(row, product, sku, product == null ? null : assembler.cover(product.getId()));
    }

    @Override
    public void remove(Long accountId, Long id) {
        requireOwn(accountId, id);
        cartMapper.deleteById(id);
    }

    @Override
    public int removeChecked(Long accountId) {
        List<CartItem> rows = cartMapper.selectList(Wrappers.<CartItem>lambdaQuery()
                .eq(CartItem::getAccountId, accountId)
                .eq(CartItem::getChecked, true));
        int n = 0;
        for (CartItem row : rows) {
            if (!invalid(row)) {
                cartMapper.deleteById(row.getId());
                n++;
            }
        }
        return n;
    }

    @Override
    public int checkAll(Long accountId, boolean checked) {
        List<CartItem> rows = cartMapper.selectList(Wrappers.<CartItem>lambdaQuery()
                .eq(CartItem::getAccountId, accountId));
        int n = 0;
        for (CartItem row : rows) {
            if (invalid(row)) {
                continue;
            }
            CartItem update = new CartItem();
            update.setId(row.getId());
            update.setChecked(checked);
            update.setUpdatedAt(LocalDateTime.now());
            cartMapper.updateById(update);
            n++;
        }
        return n;
    }

    @Override
    public int merge(Long accountId, CartMergeRequest request) {
        if (request.getItems() == null || request.getItems().isEmpty()) {
            return 0;
        }
        int n = 0;
        for (CartAddRequest item : request.getItems()) {
            if (item.getProductId() == null) {
                continue;
            }
            try {
                add(accountId, item);
                n++;
            } catch (BizException ignore) {
                // 本地加购的商品可能已下架 → 合并时跳过
            }
        }
        return n;
    }

    /* ---------------- 内部 ---------------- */

    private CartItem requireOwn(Long accountId, Long id) {
        CartItem row = cartMapper.selectById(id);
        if (row == null || !row.getAccountId().equals(accountId)) {
            throw new BizException(404, "购物车商品不存在");
        }
        return row;
    }

    private Sku resolveSku(CartAddRequest request) {
        if (request.getSkuId() != null) {
            Sku sku = skuMapper.selectById(request.getSkuId());
            return sku == null || Boolean.FALSE.equals(sku.getEnabled()) ? null : sku;
        }
        List<Sku> skus = skuMapper.selectList(Wrappers.<Sku>lambdaQuery()
                .eq(Sku::getProductId, request.getProductId())
                .eq(Sku::getEnabled, true));
        if (skus.isEmpty()) {
            return null;
        }
        String key = request.getSpecKey();
        if (!StringUtils.hasText(key) && request.getSpec() != null) {
            key = assembler.buildSpecKey(request.getSpec());
        }
        if (!StringUtils.hasText(key)) {
            return skus.get(0);
        }
        String finalKey = key;
        return skus.stream().filter(s -> finalKey.equals(s.getSpecKey())).findFirst().orElse(skus.get(0));
    }

    /** 商品下架 / SKU 失效 / 无库存 → 行失效 */
    private boolean invalid(CartItem row) {
        Product product = productMapper.selectById(row.getProductId());
        Sku sku = skuMapper.selectById(row.getSkuId());
        if (product == null || Boolean.TRUE.equals(product.getOffShelf())) {
            return true;
        }
        return sku == null || Boolean.FALSE.equals(sku.getEnabled()) || sku.getStock() == null || sku.getStock() <= 0;
    }

    private CartItemVO toVO(CartItem row, Product product, Sku sku, String cover) {
        CartItemVO vo = new CartItemVO();
        vo.setId(row.getId());
        vo.setProductId(row.getProductId());
        vo.setSkuId(row.getSkuId());
        vo.setQty(row.getQty());
        vo.setChecked(Boolean.TRUE.equals(row.getChecked()));
        if (product != null) {
            vo.setName(product.getName());
            vo.setCover(cover);
            vo.setMarketPrice(product.getMarketPrice());
        }
        if (sku != null) {
            vo.setPrice(sku.getPrice());
            vo.setStock(sku.getStock());
            vo.setSpec(assembler.formatSpec(product == null ? row.getProductId() : product.getId(), sku.getSpecKey()));
        } else {
            vo.setSpec(assembler.formatSpec(row.getProductId(), row.getSpecKey()));
            vo.setPrice(product == null ? null : product.getPrice());
        }
        boolean invalid = product == null
                || Boolean.TRUE.equals(product.getOffShelf())
                || sku == null
                || Boolean.FALSE.equals(sku.getEnabled())
                || sku.getStock() == null
                || sku.getStock() <= 0;
        vo.setInvalid(invalid);
        return vo;
    }

    /** 颜色=雾黑;版本=标准版 → 颜色：雾黑 / 版本：标准版 */
    private String formatSpec(String specKey) {
        if (specKey == null || specKey.isBlank() || "默认".equals(specKey)) {
            return "默认规格";
        }
        Map<String, String> map = assembler.parseSpecKey(specKey);
        return map.entrySet().stream()
                .map(e -> e.getKey() + "：" + e.getValue())
                .reduce((a, b) -> a + " / " + b)
                .orElse(specKey);
    }
}
