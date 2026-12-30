package com.shiguang.mall.modules.cart.controller;

import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.cart.dto.CartAddRequest;
import com.shiguang.mall.modules.cart.dto.CartItemVO;
import com.shiguang.mall.modules.cart.dto.CartMergeRequest;
import com.shiguang.mall.modules.cart.service.CartService;
import com.shiguang.mall.security.UserContext;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

/**
 * 买家购物车（需要登录）
 */
@RestController
@RequestMapping("/api/app/cart")
@RequiredArgsConstructor
public class CartController {

    private final CartService cartService;
    private final UserContext userContext;

    @GetMapping
    public Result<List<CartItemVO>> list() {
        return Result.ok(cartService.list(userContext.require().id()));
    }

    @PostMapping
    public Result<CartItemVO> add(@Valid @RequestBody CartAddRequest request) {
        return Result.ok(cartService.add(userContext.require().id(), request), "已加入购物车");
    }

    @PatchMapping("/{id}")
    public Result<CartItemVO> update(@PathVariable Long id,
                                     @RequestBody Map<String, Object> body) {
        Integer qty = body.get("qty") == null ? null : ((Number) body.get("qty")).intValue();
        Boolean checked = body.get("checked") == null ? null : (Boolean) body.get("checked");
        return Result.ok(cartService.update(userContext.require().id(), id, qty, checked));
    }

    @DeleteMapping("/{id}")
    public Result<Void> remove(@PathVariable Long id) {
        cartService.remove(userContext.require().id(), id);
        return Result.ok(null, "已从购物车移除");
    }

    @DeleteMapping
    public Result<Map<String, Object>> removeChecked() {
        int n = cartService.removeChecked(userContext.require().id());
        return Result.ok(Map.of("count", n), "已删除 " + n + " 件商品");
    }

    @PatchMapping("/check-all")
    public Result<Map<String, Object>> checkAll(@RequestParam boolean checked) {
        int n = cartService.checkAll(userContext.require().id(), checked);
        return Result.ok(Map.of("count", n));
    }

    /** 登录后把未登录时本地加的购物车合并进来 */
    @PostMapping("/merge")
    public Result<Map<String, Object>> merge(@RequestBody CartMergeRequest request) {
        int n = cartService.merge(userContext.require().id(), request);
        return Result.ok(Map.of("merged", n));
    }
}
