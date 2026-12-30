package com.shiguang.mall.modules.account.controller;

import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.account.dto.AccountCreateRequest;
import com.shiguang.mall.modules.account.dto.AccountPageResponse;
import com.shiguang.mall.modules.account.dto.AccountVO;
import com.shiguang.mall.modules.account.service.AccountService;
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

import java.util.Map;

/**
 * 账号管理（管理员）
 * 权限由 AuthInterceptor 统一拦：/api/admin/** 需要 role=admin
 */
@RestController
@RequestMapping("/api/admin/accounts")
@RequiredArgsConstructor
public class AdminAccountController {

    private final AccountService accountService;

    @GetMapping
    public Result<AccountPageResponse> page(@RequestParam(required = false) String keyword,
                                            @RequestParam(required = false) String role,
                                            @RequestParam(defaultValue = "1") long page,
                                            @RequestParam(defaultValue = "8") long size) {
        return Result.ok(accountService.page(keyword, role, page, size));
    }

    @PostMapping
    public Result<AccountVO> create(@Valid @RequestBody AccountCreateRequest request) {
        return Result.ok(accountService.create(request), "账号创建成功");
    }

    @DeleteMapping("/{id}")
    public Result<Map<String, Object>> delete(@PathVariable Long id) {
        accountService.delete(id);
        return Result.ok(Map.of("id", id), "账号已删除");
    }

    @PatchMapping("/{id}/status")
    public Result<AccountVO> updateStatus(@PathVariable Long id,
                                          @RequestBody(required = false) Map<String, String> body) {
        String status = body == null ? null : body.get("status");
        AccountVO vo = accountService.updateStatus(id, status);
        return Result.ok(vo, "已禁用".equals(vo.getStatus()) ? "账号已停用" : "账号已启用");
    }
}
