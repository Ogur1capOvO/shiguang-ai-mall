package com.shiguang.mall.modules.order.service.impl;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.shiguang.mall.common.BizException;
import com.shiguang.mall.modules.account.entity.Account;
import com.shiguang.mall.modules.account.mapper.AccountMapper;
import com.shiguang.mall.modules.cart.entity.CartItem;
import com.shiguang.mall.modules.cart.dto.CartAddRequest;
import com.shiguang.mall.modules.cart.mapper.CartItemMapper;
import com.shiguang.mall.modules.cart.service.CartService;
import com.shiguang.mall.modules.coupon.dto.CouponVO;
import com.shiguang.mall.modules.coupon.service.CouponService;
import com.shiguang.mall.modules.order.dto.CreateOrderRequest;
import com.shiguang.mall.modules.order.dto.OrderItemVO;
import com.shiguang.mall.modules.order.dto.OrderPageResponse;
import com.shiguang.mall.modules.order.dto.OrderVO;
import com.shiguang.mall.modules.order.dto.ProfileResponse;
import com.shiguang.mall.modules.order.entity.Order;
import com.shiguang.mall.modules.order.entity.OrderItem;
import com.shiguang.mall.modules.order.mapper.OrderItemMapper;
import com.shiguang.mall.modules.order.mapper.OrderMapper;
import com.shiguang.mall.modules.order.service.OrderService;
import com.shiguang.mall.modules.product.entity.Product;
import com.shiguang.mall.modules.product.entity.Sku;
import com.shiguang.mall.modules.product.mapper.ProductMapper;
import com.shiguang.mall.modules.product.mapper.SkuMapper;
import com.shiguang.mall.modules.product.service.ProductAssembler;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

@Service
@RequiredArgsConstructor
public class OrderServiceImpl implements OrderService {

    private static final DateTimeFormatter NO_STAMP = DateTimeFormatter.ofPattern("yyyyMMddHHmmss");
    private static final List<String> STATUSES = List.of("全部", "待付款", "待发货", "已发货", "已完成", "已取消");

    private final OrderMapper orderMapper;
    private final OrderItemMapper orderItemMapper;
    private final CartItemMapper cartMapper;
    private final ProductMapper productMapper;
    private final SkuMapper skuMapper;
    private final AccountMapper accountMapper;
    private final CouponService couponService;
    private final CartService cartService;
    private final ProductAssembler assembler;

    @Override
    @Transactional
    public OrderVO create(Long accountId, CreateOrderRequest request) {
        List<CartItem> cartRows = cartMapper.selectList(Wrappers.<CartItem>lambdaQuery()
                .eq(CartItem::getAccountId, accountId)
                .eq(CartItem::getChecked, true));
        if (cartRows.isEmpty()) {
            throw new BizException("请先勾选要结算的商品");
        }

        BigDecimal itemsAmount = BigDecimal.ZERO;
        List<OrderItem> items = new ArrayList<>();
        for (CartItem row : cartRows) {
            Product product = productMapper.selectById(row.getProductId());
            Sku sku = skuMapper.selectById(row.getSkuId());
            if (product == null || Boolean.TRUE.equals(product.getOffShelf())) {
                throw new BizException("「" + (product == null ? "商品" : product.getName()) + "」已下架，请先移出购物车");
            }
            if (sku == null || Boolean.FALSE.equals(sku.getEnabled())) {
                throw new BizException("「" + product.getName() + "」所选规格已失效");
            }
            int qty = row.getQty() == null ? 1 : row.getQty();
            if (sku.getStock() == null || sku.getStock() < qty) {
                throw new BizException("「" + product.getName() + "」库存不足，当前仅剩 " + (sku.getStock() == null ? 0 : sku.getStock()) + " 件");
            }

            OrderItem item = new OrderItem();
            item.setProductId(product.getId());
            item.setSkuId(sku.getId());
            item.setName(product.getName());
            item.setSpec(assembler.formatSpec(product.getId(), sku.getSpecKey()));
            item.setCover(assembler.cover(product.getId()));
            item.setPrice(sku.getPrice());
            item.setMarketPrice(product.getMarketPrice());
            item.setQty(qty);
            items.add(item);

            itemsAmount = itemsAmount.add(sku.getPrice().multiply(BigDecimal.valueOf(qty)));
        }

        CouponVO coupon = couponService.bestFor(itemsAmount, request.getCouponId());
        BigDecimal discount = coupon == null ? BigDecimal.ZERO : coupon.getMinus();
        if (discount.compareTo(itemsAmount) > 0) {
            discount = itemsAmount;
        }
        BigDecimal amount = itemsAmount.subtract(discount).max(BigDecimal.ZERO);

        Account buyer = accountMapper.selectById(accountId);

        Order order = new Order();
        order.setOrderNo("#SG" + LocalDateTime.now().format(NO_STAMP)
                + String.format("%03d", ThreadLocalRandom.current().nextInt(1000)));
        order.setAccountId(accountId);
        order.setStatus("待付款");
        order.setItemsAmount(itemsAmount);
        order.setDiscount(discount);
        order.setAmount(amount);
        order.setCouponId(coupon == null ? null : coupon.getId());
        order.setReceiverName(StringUtils.hasText(request.getReceiverName()) ? request.getReceiverName()
                : (buyer == null ? "" : buyer.getName()));
        order.setReceiverPhone(StringUtils.hasText(request.getReceiverPhone()) ? request.getReceiverPhone()
                : (buyer == null ? "" : buyer.getPhone()));
        order.setAddress(StringUtils.hasText(request.getAddress()) ? request.getAddress() : "陕西省西安市 雁塔区");
        order.setRemark(request.getRemark());
        orderMapper.insert(order);

        for (OrderItem item : items) {
            item.setOrderId(order.getId());
            orderItemMapper.insert(item);

            // 扣库存 + 加销量（同时更新 SKU 与商品汇总）
            Sku sku = skuMapper.selectById(item.getSkuId());
            sku.setStock(Math.max(0, sku.getStock() - item.getQty()));
            skuMapper.updateById(sku);

            Product product = productMapper.selectById(item.getProductId());
            product.setStock(Math.max(0, (product.getStock() == null ? 0 : product.getStock()) - item.getQty()));
            product.setSales((product.getSales() == null ? 0 : product.getSales()) + item.getQty());
            productMapper.updateById(product);
        }

        if (coupon != null) {
            couponService.markUsed(coupon.getId());
        }

        // 下单成功后清空已勾选的购物车行
        cartRows.forEach(row -> cartMapper.deleteById(row.getId()));
        return toVO(orderMapper.selectById(order.getId()));
    }

    @Override
    public List<OrderVO> mine(Long accountId, String status) {
        var query = Wrappers.<Order>lambdaQuery()
                .eq(Order::getAccountId, accountId)
                .orderByDesc(Order::getId);
        if (StringUtils.hasText(status) && !"全部".equals(status)) {
            // 买家端把「已发货」叫「待收货」，这里做个映射
            query.eq(Order::getStatus, "待收货".equals(status) ? "已发货" : status);
        }
        return withItems(orderMapper.selectList(query));
    }

    @Override
    public OrderVO mineDetail(Long accountId, String orderNo) {
        Order order = requireOwn(accountId, orderNo);
        return toVO(order);
    }

    @Override
    public OrderVO pay(Long accountId, String orderNo) {
        Order order = requireOwn(accountId, orderNo);
        if (!"待付款".equals(order.getStatus())) {
            throw new BizException("该订单当前状态不能支付");
        }
        order.setStatus("待发货");
        order.setPaidAt(LocalDateTime.now());
        orderMapper.updateById(order);
        return toVO(orderMapper.selectById(order.getId()));
    }

    @Override
    public OrderVO receive(Long accountId, String orderNo) {
        Order order = requireOwn(accountId, orderNo);
        if (!"已发货".equals(order.getStatus())) {
            throw new BizException("该订单还不能确认收货");
        }
        order.setStatus("已完成");
        order.setFinishedAt(LocalDateTime.now());
        orderMapper.updateById(order);
        return toVO(orderMapper.selectById(order.getId()));
    }

    @Override
    @Transactional
    public OrderVO cancel(Long accountId, String orderNo) {
        Order order = requireOwn(accountId, orderNo);
        if (!"待付款".equals(order.getStatus()) && !"待发货".equals(order.getStatus())) {
            throw new BizException("该订单当前状态不能取消");
        }
        // 未发货取消：库存退回、销量回滚
        restoreStock(order);
        order.setStatus("已取消");
        order.setCanceledAt(LocalDateTime.now());
        orderMapper.updateById(order);
        return toVO(orderMapper.selectById(order.getId()));
    }

    @Override
    @Transactional
    public int reorder(Long accountId, String orderNo) {
        Order order = requireOwn(accountId, orderNo);
        List<OrderItem> items = orderItemMapper.selectList(Wrappers.<OrderItem>lambdaQuery()
                .eq(OrderItem::getOrderId, order.getId()));
        int added = 0;
        for (OrderItem item : items) {
            CartAddRequest request = new CartAddRequest();
            request.setProductId(item.getProductId());
            request.setSkuId(item.getSkuId());
            request.setQty(item.getQty() == null ? 1 : item.getQty());
            try {
                cartService.add(accountId, request);
                added++;
            } catch (Exception ignore) {
                // 商品下架 / SKU 失效就跳过
            }
        }
        return added;
    }

    /** 只能操作自己的订单，越权按「订单不存在」处理 */
    private Order requireOwn(Long accountId, String orderNo) {
        Order order = orderMapper.selectOne(Wrappers.<Order>lambdaQuery()
                .eq(Order::getOrderNo, orderNo)
                .eq(Order::getAccountId, accountId)
                .last("LIMIT 1"));
        if (order == null) {
            throw new BizException(404, "订单不存在");
        }
        return order;
    }

    @Override
    public ProfileResponse profile(Long accountId) {
        Account account = accountMapper.selectById(accountId);
        if (account == null) {
            throw new BizException(401, "登录状态已失效，请重新登录");
        }
        List<Order> all = orderMapper.selectList(Wrappers.<Order>lambdaQuery().eq(Order::getAccountId, accountId));

        ProfileResponse response = new ProfileResponse();
        Map<String, Object> user = new LinkedHashMap<>();
        user.put("id", account.getId());
        user.put("name", account.getName());
        user.put("account", account.getAccount());
        user.put("avatar", account.getName() == null ? "买" : account.getName().substring(0, 1));
        user.put("level", "普通会员");
        user.put("growth", 0);
        response.setUser(user);

        Map<String, Long> counts = new LinkedHashMap<>();
        counts.put("waitPay", countBy(all, "待付款"));
        counts.put("waitShip", countBy(all, "待发货"));
        counts.put("waitReceive", countBy(all, "已发货"));
        counts.put("waitComment", countBy(all, "已完成") > 0 ? 0L : 0L);
        counts.put("aftersale", 0L);
        counts.put("coupon", (long) couponService.listActive().size());
        counts.put("collect", 0L);
        counts.put("footprint", 0L);
        counts.put("points", 0L);
        counts.put("address", 0L);
        response.setCounts(counts);

        response.setOrders(withItems(all.stream().filter(o -> !"已取消".equals(o.getStatus())).limit(3).toList()));
        return response;
    }

    @Override
    public OrderPageResponse adminPage(String status, String keyword, long pageNo, long size) {
        var query = Wrappers.<Order>lambdaQuery();
        if (StringUtils.hasText(status) && !"全部".equals(status)) {
            query.eq(Order::getStatus, status);
        }
        if (StringUtils.hasText(keyword)) {
            String kw = keyword.trim();
            query.and(w -> w.like(Order::getOrderNo, kw)
                    .or().like(Order::getReceiverName, kw)
                    .or().like(Order::getReceiverPhone, kw));
        }
        query.orderByDesc(Order::getId);

        Page<Order> p = orderMapper.selectPage(new Page<>(Math.max(1, pageNo), Math.min(50, Math.max(1, size))), query);
        List<OrderVO> list = withItems(p.getRecords());
        Map<Long, OrderVO> byId = new LinkedHashMap<>();
        list.forEach(vo -> byId.put(vo.getId(), vo));

        OrderPageResponse response = new OrderPageResponse();
        response.setList(list);
        response.setTotal(p.getTotal());
        response.setPage(p.getCurrent());
        response.setSize(p.getSize());
        response.setPages(Math.max(1, p.getPages()));
        response.setStatuses(STATUSES);

        Map<String, Long> counts = new LinkedHashMap<>();
        for (String s : STATUSES) {
            counts.put(s, "全部".equals(s) ? orderMapper.selectCount(null)
                    : orderMapper.selectCount(Wrappers.<Order>lambdaQuery().eq(Order::getStatus, s)));
        }
        response.setCounts(counts);
        return response;
    }

    @Override
    public OrderVO byNo(String orderNo) {
        return toVO(requireOrder(orderNo));
    }

    @Override
    public OrderVO ship(String orderNo) {
        Order order = requireOrder(orderNo);
        if (!"待发货".equals(order.getStatus())) {
            throw new BizException("该订单不是待发货状态");
        }
        order.setStatus("已发货");
        order.setShippedAt(LocalDateTime.now());
        orderMapper.updateById(order);
        return toVO(orderMapper.selectById(order.getId()));
    }

    @Override
    public OrderVO urge(String orderNo) {
        Order order = requireOrder(orderNo);
        return toVO(order);
    }

    @Override
    @Transactional
    public void delete(String orderNo) {
        Order order = requireOrder(orderNo);
        List<OrderItem> items = orderItemMapper.selectList(Wrappers.<OrderItem>lambdaQuery()
                .eq(OrderItem::getOrderId, order.getId()));
        // 未发货的订单删掉时把库存还回去
        if (!"已发货".equals(order.getStatus()) && !"已完成".equals(order.getStatus())) {
            restoreStock(order, items);
        }
        items.forEach(item -> orderItemMapper.deleteById(item.getId()));
        orderMapper.deleteById(order.getId());
    }

    /** 库存退回 + 销量回滚（下单/删单/取消共用） */
    private void restoreStock(Order order) {
        restoreStock(order, orderItemMapper.selectList(Wrappers.<OrderItem>lambdaQuery()
                .eq(OrderItem::getOrderId, order.getId())));
    }

    private void restoreStock(Order order, List<OrderItem> items) {
        for (OrderItem item : items) {
            if (item.getSkuId() != null) {
                Sku sku = skuMapper.selectById(item.getSkuId());
                if (sku != null) {
                    sku.setStock((sku.getStock() == null ? 0 : sku.getStock()) + item.getQty());
                    skuMapper.updateById(sku);
                }
            }
            Product product = productMapper.selectById(item.getProductId());
            if (product != null) {
                product.setStock((product.getStock() == null ? 0 : product.getStock()) + item.getQty());
                product.setSales(Math.max(0, (product.getSales() == null ? 0 : product.getSales()) - item.getQty()));
                productMapper.updateById(product);
            }
        }
    }

    /* ---------------- 内部 ---------------- */

    private Order requireOrder(String orderNo) {
        Order order = orderMapper.selectOne(Wrappers.<Order>lambdaQuery()
                .eq(Order::getOrderNo, orderNo)
                .last("LIMIT 1"));
        if (order == null) {
            throw new BizException(404, "订单不存在");
        }
        return order;
    }

    private long countBy(List<Order> orders, String status) {
        return orders.stream().filter(o -> status.equals(o.getStatus())).count();
    }

    private List<OrderVO> withItems(List<Order> orders) {
        if (orders.isEmpty()) {
            return List.of();
        }
        Map<Long, List<OrderItem>> itemsByOrder = new LinkedHashMap<>();
        List<Long> ids = orders.stream().map(Order::getId).toList();
        orderItemMapper.selectList(Wrappers.<OrderItem>lambdaQuery().in(OrderItem::getOrderId, ids))
                .forEach(item -> itemsByOrder.computeIfAbsent(item.getOrderId(), k -> new ArrayList<>()).add(item));

        List<OrderVO> result = new ArrayList<>();
        for (Order order : orders) {
            OrderVO vo = baseVO(order);
            vo.setItems(itemsByOrder.getOrDefault(order.getId(), List.of()).stream().map(item -> {
                OrderItemVO itemVO = new OrderItemVO();
                itemVO.setProductId(item.getProductId());
                itemVO.setSkuId(item.getSkuId());
                itemVO.setName(item.getName());
                itemVO.setSpec(item.getSpec());
                itemVO.setCover(item.getCover());
                itemVO.setPrice(item.getPrice());
                itemVO.setMarketPrice(item.getMarketPrice());
                itemVO.setQty(item.getQty());
                return itemVO;
            }).toList());
            result.add(vo);
        }
        return result;
    }

    private OrderVO toVO(Order order) {
        OrderVO vo = baseVO(order);
        List<OrderItem> items = orderItemMapper.selectList(Wrappers.<OrderItem>lambdaQuery()
                .eq(OrderItem::getOrderId, order.getId()));
        vo.setItems(items.stream().map(item -> {
            OrderItemVO itemVO = new OrderItemVO();
            itemVO.setProductId(item.getProductId());
            itemVO.setSkuId(item.getSkuId());
            itemVO.setName(item.getName());
            itemVO.setSpec(item.getSpec());
            itemVO.setCover(item.getCover());
            itemVO.setPrice(item.getPrice());
            itemVO.setMarketPrice(item.getMarketPrice());
            itemVO.setQty(item.getQty());
            return itemVO;
        }).toList());
        return vo;
    }

    private OrderVO baseVO(Order order) {
        OrderVO vo = new OrderVO();
        vo.setId(order.getId());
        vo.setOrderNo(order.getOrderNo());
        vo.setStatus(order.getStatus());
        vo.setItemsAmount(order.getItemsAmount());
        vo.setDiscount(order.getDiscount());
        vo.setAmount(order.getAmount());
        vo.setBuyerName(order.getReceiverName());
        vo.setBuyerPhone(order.getReceiverPhone());
        vo.setAddress(order.getAddress());
        vo.setRemark(order.getRemark());
        vo.setCreatedAt(order.getCreatedAt());
        vo.setPaidAt(order.getPaidAt());
        vo.setShippedAt(order.getShippedAt());
        vo.setFinishedAt(order.getFinishedAt());
        vo.setCanceledAt(order.getCanceledAt());
        return vo;
    }

    private String formatSpec(String specKey) {
        if (specKey == null || specKey.isBlank() || "默认".equals(specKey)) {
            return "默认规格";
        }
        return assembler.parseSpecKey(specKey).entrySet().stream()
                .map(e -> e.getKey() + "：" + e.getValue())
                .reduce((a, b) -> a + " / " + b)
                .orElse(specKey);
    }
}
