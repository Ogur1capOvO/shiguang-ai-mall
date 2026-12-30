package com.shiguang.mall.modules.order.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("sp_order")
public class Order {

    @TableId(type = IdType.AUTO)
    private Long id;

    private String orderNo;

    private Long accountId;

    /** 待付款 / 待发货 / 已发货 / 已完成 / 已取消 */
    private String status;

    private BigDecimal itemsAmount;

    private BigDecimal discount;

    private BigDecimal amount;

    private Long couponId;

    private String receiverName;

    private String receiverPhone;

    private String address;

    private String remark;

    @TableField("created_at")
    private LocalDateTime createdAt;

    private LocalDateTime paidAt;

    private LocalDateTime shippedAt;

    private LocalDateTime finishedAt;

    private LocalDateTime canceledAt;
}
