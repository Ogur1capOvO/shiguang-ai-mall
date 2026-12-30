package com.shiguang.mall.modules.system.service;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.shiguang.mall.modules.category.entity.Category;
import com.shiguang.mall.modules.category.mapper.CategoryMapper;
import com.shiguang.mall.modules.account.entity.Account;
import com.shiguang.mall.modules.account.mapper.AccountMapper;
import com.shiguang.mall.modules.order.entity.Order;
import com.shiguang.mall.modules.order.entity.OrderItem;
import com.shiguang.mall.modules.order.mapper.OrderItemMapper;
import com.shiguang.mall.modules.order.mapper.OrderMapper;
import com.shiguang.mall.modules.product.entity.Product;
import com.shiguang.mall.modules.product.mapper.ProductMapper;
import com.shiguang.mall.modules.product.service.ProductAssembler;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 仪表盘聚合：KPI、14 天趋势、分类占比、待处理订单、热销 Top5
 * 全部来自 SQL/内存聚合，不再依赖前端 mock
 */
@Service
@RequiredArgsConstructor
public class DashboardService {

    private static final DateTimeFormatter MD = DateTimeFormatter.ofPattern("MM/dd");
    private static final List<String> PALETTE = List.of("#FF5A2D", "#7A5AF8", "#1FA25A", "#E0A830", "#2E6BD8", "#D6453D");

    private final OrderMapper orderMapper;
    private final OrderItemMapper orderItemMapper;
    private final ProductMapper productMapper;
    private final CategoryMapper categoryMapper;
    private final AccountMapper accountMapper;
    private final ProductAssembler assembler;

    public Map<String, Object> dashboard() {
        LocalDate today = LocalDate.now();
        LocalDateTime startOfToday = today.atStartOfDay();
        LocalDateTime start14 = today.minusDays(13).atStartOfDay();

        List<Order> orders = orderMapper.selectList(Wrappers.<Order>lambdaQuery()
                .ne(Order::getStatus, "已取消")
                .orderByDesc(Order::getId));

        BigDecimal todayAmount = orders.stream()
                .filter(o -> o.getCreatedAt() != null && !o.getCreatedAt().isBefore(startOfToday))
                .map(o -> nz(o.getAmount()))
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        long todayOrders = orders.stream()
                .filter(o -> o.getCreatedAt() != null && !o.getCreatedAt().isBefore(startOfToday))
                .count();

        Long newUsers = accountMapper.selectCount(Wrappers.<Account>lambdaQuery()
                .eq(Account::getRole, "user")
                .ge(Account::getCreatedAt, startOfToday));
        Long pendingShip = orderMapper.selectCount(Wrappers.<Order>lambdaQuery().eq(Order::getStatus, "待发货"));

        Map<String, Object> data = new LinkedHashMap<>();
        data.put("kpis", List.of(
                kpi("今日销售额", todayAmount, "¥", "¥", "o", "实时统计"),
                kpi("今日订单", BigDecimal.valueOf(todayOrders), "", "✓", "g", "实时统计"),
                kpi("新增用户", BigDecimal.valueOf(newUsers == null ? 0 : newUsers), "", "+", "b", "今日注册"),
                kpi("待发货订单", BigDecimal.valueOf(pendingShip == null ? 0 : pendingShip), "", "◷", "a", "需尽快处理")
        ));
        data.put("trend", trend(start14));
        data.put("categoryShare", categoryShare(start14));
        data.put("weekAmount", weekAmount(today));
        data.put("pending", pendingOrders());
        data.put("top", topProducts());
        return data;
    }

    /** 商城登录页左侧的经营数据卡 */
    public Map<String, Object> loginSummary() {
        LocalDate today = LocalDate.now();
        List<Order> orders = orderMapper.selectList(Wrappers.<Order>lambdaQuery().ne(Order::getStatus, "已取消"));
        BigDecimal todayAmount = orders.stream()
                .filter(o -> o.getCreatedAt() != null && !o.getCreatedAt().isBefore(today.atStartOfDay()))
                .map(o -> nz(o.getAmount()))
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        long done = orders.stream().filter(o -> "已完成".equals(o.getStatus()) || "已发货".equals(o.getStatus())).count();
        int rate = orders.isEmpty() ? 0 : (int) Math.round(done * 100.0 / orders.size());
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("todayAmount", todayAmount);
        data.put("orderRate", rate);
        return data;
    }

    /* ---------------- 内部 ---------------- */

    private Map<String, Object> kpi(String label, BigDecimal value, String unit, String icon, String tone, String trend) {
        Map<String, Object> map = new LinkedHashMap<>();
        map.put("label", label);
        map.put("value", value);
        map.put("unit", unit);
        map.put("icon", icon);
        map.put("tone", tone);
        map.put("trend", trend);
        return map;
    }

    private List<Map<String, Object>> trend(LocalDateTime since) {
        Map<String, long[]> byDay = new LinkedHashMap<>();
        for (Order order : orderMapper.selectList(Wrappers.<Order>lambdaQuery()
                .ne(Order::getStatus, "已取消")
                .ge(Order::getCreatedAt, since))) {
            if (order.getCreatedAt() == null) {
                continue;
            }
            String key = order.getCreatedAt().toLocalDate().format(MD);
            long[] acc = byDay.computeIfAbsent(key, k -> new long[2]);
            acc[0] += nz(order.getAmount()).longValue();
            acc[1] += 1;
        }

        List<Map<String, Object>> list = new ArrayList<>();
        LocalDate start = since.toLocalDate();
        for (int i = 0; i < 14; i++) {
            String key = start.plusDays(i).format(MD);
            long[] acc = byDay.getOrDefault(key, new long[2]);
            Map<String, Object> point = new LinkedHashMap<>();
            point.put("date", key);
            point.put("amount", acc[0]);
            point.put("orders", acc[1]);
            list.add(point);
        }
        return list;
    }

    private List<Map<String, Object>> categoryShare(LocalDateTime since) {
        List<Long> orderIds = orderMapper.selectList(Wrappers.<Order>lambdaQuery()
                        .ne(Order::getStatus, "已取消")
                        .ge(Order::getCreatedAt, since))
                .stream().map(Order::getId).toList();

        Map<Long, String> categoryNames = new LinkedHashMap<>();
        categoryMapper.selectList(Wrappers.<Category>lambdaQuery()).forEach(c -> categoryNames.put(c.getId(), c.getName()));

        Map<Long, Product> products = new LinkedHashMap<>();
        productMapper.selectList(Wrappers.<Product>lambdaQuery()).forEach(p -> products.put(p.getId(), p));

        Map<String, BigDecimal> byCategory = new LinkedHashMap<>();
        if (!orderIds.isEmpty()) {
            List<OrderItem> items = orderItemMapper.selectList(Wrappers.<OrderItem>lambdaQuery()
                    .in(OrderItem::getOrderId, orderIds));
            for (OrderItem item : items) {
                Product product = products.get(item.getProductId());
                if (product == null) {
                    continue;
                }
                String name = categoryNames.getOrDefault(product.getCategoryId(), "其它");
                BigDecimal amount = nz(item.getPrice()).multiply(BigDecimal.valueOf(item.getQty() == null ? 0 : item.getQty()));
                byCategory.merge(name, amount, BigDecimal::add);
            }
        }

        BigDecimal total = byCategory.values().stream().reduce(BigDecimal.ZERO, BigDecimal::add);
        List<Map<String, Object>> list = new ArrayList<>();
        int i = 0;
        for (Map.Entry<String, BigDecimal> entry : byCategory.entrySet()) {
            long percent = total.compareTo(BigDecimal.ZERO) == 0 ? 0
                    : entry.getValue().multiply(BigDecimal.valueOf(100)).divide(total, 0, RoundingMode.HALF_UP).longValue();
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("name", entry.getKey());
            item.put("percent", percent);
            item.put("color", PALETTE.get(i % PALETTE.size()));
            list.add(item);
            i++;
        }
        return list;
    }

    private BigDecimal weekAmount(LocalDate today) {
        return orderMapper.selectList(Wrappers.<Order>lambdaQuery()
                        .ne(Order::getStatus, "已取消")
                        .ge(Order::getCreatedAt, today.minusDays(6).atStartOfDay()))
                .stream().map(o -> nz(o.getAmount())).reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    private List<Map<String, Object>> pendingOrders() {
        List<Order> orders = orderMapper.selectList(Wrappers.<Order>lambdaQuery()
                .in(Order::getStatus, List.of("待付款", "待发货"))
                .orderByDesc(Order::getId)
                .last("LIMIT 3"));
        List<Map<String, Object>> list = new ArrayList<>();
        for (Order order : orders) {
            List<OrderItem> items = orderItemMapper.selectList(Wrappers.<OrderItem>lambdaQuery()
                    .eq(OrderItem::getOrderId, order.getId()));
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("orderNo", order.getOrderNo());
            item.put("name", items.isEmpty() ? "订单商品" : items.get(0).getName());
            item.put("thumb", items.isEmpty() ? null : items.get(0).getCover());
            item.put("status", order.getStatus());
            item.put("amount", order.getAmount());
            list.add(item);
        }
        return list;
    }

    private List<Map<String, Object>> topProducts() {
        List<Product> products = productMapper.selectList(Wrappers.<Product>lambdaQuery()
                .orderByDesc(Product::getSales)
                .last("LIMIT 5"));
        Map<Long, String> covers = assembler.coverMap(products.stream().map(Product::getId).toList());
        List<Map<String, Object>> list = new ArrayList<>();
        for (Product product : products) {
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("id", product.getId());
            item.put("name", product.getName());
            item.put("cover", covers.get(product.getId()));
            item.put("sales", product.getSales());
            item.put("amount", nz(product.getPrice()).multiply(BigDecimal.valueOf(product.getSales() == null ? 0 : product.getSales())));
            item.put("stock", product.getStock());
            item.put("offShelf", Boolean.TRUE.equals(product.getOffShelf()));
            list.add(item);
        }
        return list;
    }

    private BigDecimal nz(BigDecimal value) {
        return value == null ? BigDecimal.ZERO : value;
    }
}
