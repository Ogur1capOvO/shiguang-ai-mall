package com.shiguang.mall.modules.coupon.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableField;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;

@Data
@TableName("sp_coupon")
public class Coupon {

    @TableId(type = IdType.AUTO)
    private Long id;

    private String label;

    private BigDecimal threshold;

    private BigDecimal minus;

    /** 进行中 / 已停用 */
    private String status;

    private LocalDate startAt;

    private LocalDate endAt;

    private Integer claimed;

    private Integer used;

    @TableField("created_at")
    private LocalDateTime createdAt;
}
