package com.shiguang.mall.bootstrap;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.shiguang.mall.modules.account.entity.Account;
import com.shiguang.mall.modules.account.mapper.AccountMapper;
import com.shiguang.mall.modules.coupon.entity.Coupon;
import com.shiguang.mall.modules.coupon.mapper.CouponMapper;
import com.shiguang.mall.modules.order.entity.Order;
import com.shiguang.mall.modules.order.entity.OrderItem;
import com.shiguang.mall.modules.order.mapper.OrderItemMapper;
import com.shiguang.mall.modules.order.mapper.OrderMapper;
import com.shiguang.mall.modules.product.entity.Product;
import com.shiguang.mall.modules.product.entity.Sku;
import com.shiguang.mall.modules.product.mapper.ProductMapper;
import com.shiguang.mall.modules.product.mapper.SkuMapper;
import com.shiguang.mall.modules.product.service.ProductAssembler;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;

/**
 * 演示订单 / 优惠券种子（表里已有数据就跳过）
 *
 * 订单时间按「今天往前推 N 天」生成，仪表盘的今天/近 14 天趋势才有真实数据；
 * 订单分散在不同买家账号下，会员列表的订单数与消费额也就有了真实聚合来源。
 */
@Slf4j
@Component
@org.springframework.core.annotation.Order(3)
@RequiredArgsConstructor
@ConditionalOnProperty(name = "mall.seed.enabled", havingValue = "true", matchIfMissing = true)
public class OrderSeeder implements ApplicationRunner {

    private final CouponMapper couponMapper;
    private final OrderMapper orderMapper;
    private final OrderItemMapper orderItemMapper;
    private final ProductMapper productMapper;
    private final SkuMapper skuMapper;
    private final AccountMapper accountMapper;
    private final ProductAssembler assembler;

    /**
     * 订单种子：单号、商品 SKU、数量、收件人、状态、几天前、下单时间、所属账号
     * 前 3 单挂在 13800004210（林小满）名下，便于「我的订单」有数据；
     * 其余按收件人分散到对应会员账号。
     */
    private static final Object[][] ORDERS = {
            {"#SG202610150012", "DG-2026-001", 1, "陈**", "待发货", 0, "09:12", "13800004210"},
            {"#SG202610150018", "SP-2026-015", 2, "王**", "待发货", 0, "09:05", "13800004210"},
            {"#SG202610150021", "FS-2026-018", 1, "李**", "待付款", 1, "08:47", "13800004210"},
            {"#SG202610150006", "DG-2026-002", 1, "赵**", "已发货", 2, "21:33", "13612347754"},
            {"#SG202610140092", "FS-2026-021", 1, "孙**", "已完成", 3, "18:02", "13512342280"},
            {"#SG202610140076", "JJ-2026-007", 1, "周**", "已完成", 4, "16:40", "13412341907"},
            {"#SG202610140041", "DG-2026-009", 1, "吴**", "已取消", 5, "12:19", "13312345541"},
            {"#SG202610130128", "JJ-2026-011", 2, "郑**", "已完成", 6, "20:55", "13212348816"}
    };

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        reseed();
    }

    /** 重置演示订单/优惠券（供 DemoResetService 调用） */
    @Transactional
    public void reseed() {
        seedCoupons();
        seedOrders();
    }

    private void seedCoupons() {
        Long count = couponMapper.selectCount(Wrappers.emptyWrapper());
        if (count != null && count > 0) {
            return;
        }
        insertCoupon("满 300 减 50", 300, 50, "进行中", 1280, 642);
        insertCoupon("满 500 减 100", 500, 100, "进行中", 860, 318);
        insertCoupon("满 1000 减 250", 1000, 250, "进行中", 420, 96);
        insertCoupon("新人立减 20", 0, 20, "已停用", 2400, 1520);
        log.info("[seed] 已种入 4 张优惠券");
    }

    private void insertCoupon(String label, int threshold, int minus, String status, int claimed, int used) {
        Coupon coupon = new Coupon();
        coupon.setLabel(label);
        coupon.setThreshold(BigDecimal.valueOf(threshold));
        coupon.setMinus(BigDecimal.valueOf(minus));
        coupon.setStatus(status);
        coupon.setStartAt(LocalDate.now().minusDays(20));
        coupon.setEndAt(LocalDate.now().plusDays(20));
        coupon.setClaimed(claimed);
        coupon.setUsed(used);
        couponMapper.insert(coupon);
    }

    private void seedOrders() {
        Long count = orderMapper.selectCount(Wrappers.emptyWrapper());
        if (count != null && count > 0) {
            log.info("[seed] 订单表已有 {} 条数据，跳过种子", count);
            return;
        }
        Account fallback = accountMapper.selectOne(Wrappers.<Account>lambdaQuery()
                .eq(Account::getRole, "user")
                .orderByAsc(Account::getId)
                .last("LIMIT 1"));
        if (fallback == null) {
            log.warn("[seed] 没有买家账号，跳过订单种子");
            return;
        }

        LocalDate today = LocalDate.now();
        for (Object[] row : ORDERS) {
            String orderNo = (String) row[0];
            String sku = (String) row[1];
            int qty = (Integer) row[2];
            String receiver = (String) row[3];
            String status = (String) row[4];
            int daysAgo = (Integer) row[5];
            String clock = (String) row[6];
            String phone = (String) row[7];

            Product product = productMapper.selectOne(Wrappers.<Product>lambdaQuery()
                    .eq(Product::getSku, sku).last("LIMIT 1"));
            if (product == null) {
                continue;
            }
            List<Sku> skus = skuMapper.selectList(Wrappers.<Sku>lambdaQuery()
                    .eq(Sku::getProductId, product.getId()).orderByAsc(Sku::getId));
            Sku firstSku = skus.isEmpty() ? null : skus.get(0);
            BigDecimal price = firstSku == null ? product.getPrice() : firstSku.getPrice();

            Account owner = accountMapper.selectOne(Wrappers.<Account>lambdaQuery()
                    .eq(Account::getAccount, phone).last("LIMIT 1"));
            if (owner == null) {
                owner = fallback;
            }

            LocalDateTime createdAt = today.minusDays(daysAgo)
                    .atTime(Integer.parseInt(clock.substring(0, 2)), Integer.parseInt(clock.substring(3)));

            Order order = new Order();
            order.setOrderNo(orderNo);
            order.setAccountId(owner.getId());
            order.setStatus(status);
            BigDecimal itemsAmount = price.multiply(BigDecimal.valueOf(qty));
            order.setItemsAmount(itemsAmount);
            order.setDiscount(BigDecimal.ZERO);
            order.setAmount(itemsAmount);
            order.setReceiverName(receiver);
            order.setReceiverPhone(owner.getPhone());
            order.setAddress("陕西省西安市 雁塔区");
            orderMapper.insert(order);

            // 种子订单直接指定创建时间（绕开默认值）
            orderMapper.update(null, Wrappers.<Order>lambdaUpdate()
                    .eq(Order::getId, order.getId())
                    .set(Order::getCreatedAt, createdAt));

            OrderItem item = new OrderItem();
            item.setOrderId(order.getId());
            item.setProductId(product.getId());
            item.setSkuId(firstSku == null ? null : firstSku.getId());
            item.setName(product.getName());
            item.setSpec(firstSku == null ? "默认规格" : assembler.formatSpec(product.getId(), firstSku.getSpecKey()));
            item.setCover(assembler.cover(product.getId()));
            item.setPrice(price);
            item.setMarketPrice(product.getMarketPrice());
            item.setQty(qty);
            orderItemMapper.insert(item);
        }
        log.info("[seed] 已种入 {} 条演示订单", ORDERS.length);
    }
}
