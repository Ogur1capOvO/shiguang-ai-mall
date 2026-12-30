package com.shiguang.mall.modules.product.dto;

import com.shiguang.mall.modules.category.dto.CategoryVO;
import com.shiguang.mall.modules.coupon.dto.CouponVO;
import lombok.Data;

import java.util.ArrayList;
import java.util.List;

/**
 * 商城首页响应：一个请求把首页要的区块都拿回来
 *   categories 分类入口 / hot 热销 / deals 限时特惠 / fresh 新品 / coupons 优惠券
 */
@Data
public class ShopHomeResponse {

    private List<CategoryVO> categories = new ArrayList<>();
    private List<ProductCardVO> hot = new ArrayList<>();
    private List<ProductCardVO> deals = new ArrayList<>();
    private List<ProductCardVO> fresh = new ArrayList<>();
    private List<CouponVO> coupons = new ArrayList<>();
}
