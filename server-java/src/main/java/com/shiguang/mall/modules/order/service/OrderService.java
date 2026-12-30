package com.shiguang.mall.modules.order.service;

import com.shiguang.mall.modules.order.dto.CreateOrderRequest;
import com.shiguang.mall.modules.order.dto.OrderPageResponse;
import com.shiguang.mall.modules.order.dto.OrderVO;
import com.shiguang.mall.modules.order.dto.ProfileResponse;

import java.util.List;

public interface OrderService {

    /** 下单：结算购物车里「已勾选」的商品（事务：校验库存 → 算满减 → 扣库存 → 写明细） */
    OrderVO create(Long accountId, CreateOrderRequest request);

    /** 我的订单（可按状态筛选） */
    List<OrderVO> mine(Long accountId, String status);

    /** 我的订单详情（只能看自己的） */
    OrderVO mineDetail(Long accountId, String orderNo);

    /** 付款：待付款 → 待发货 */
    OrderVO pay(Long accountId, String orderNo);

    /** 确认收货：已发货 → 已完成 */
    OrderVO receive(Long accountId, String orderNo);

    /** 取消订单：待付款 / 待发货 → 已取消（库存退回） */
    OrderVO cancel(Long accountId, String orderNo);

    /** 再来一单：把订单里的商品按 SKU 重新加入购物车 */
    int reorder(Long accountId, String orderNo);

    /** 个人中心汇总 */
    ProfileResponse profile(Long accountId);

    /* ---------------- 管理端 ---------------- */

    OrderPageResponse adminPage(String status, String keyword, long page, long size);

    OrderVO byNo(String orderNo);

    OrderVO ship(String orderNo);

    /** 催付（演示：只回执，不改状态） */
    OrderVO urge(String orderNo);

    /** 删除订单（管理端清理异常单；未发货的会把库存还回去） */
    void delete(String orderNo);
}
