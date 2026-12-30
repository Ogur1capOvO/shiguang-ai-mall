package com.shiguang.mall.modules.member.controller;

import com.shiguang.mall.common.PageResponse;
import com.shiguang.mall.common.Result;
import com.shiguang.mall.modules.member.dto.MemberVO;
import com.shiguang.mall.modules.member.service.MemberService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * 会员管理（管理员）
 */
@RestController
@RequestMapping("/api/admin/members")
@RequiredArgsConstructor
public class MemberController {

    private final MemberService memberService;

    @GetMapping
    public Result<PageResponse<MemberVO>> page(@RequestParam(required = false) String keyword,
                                               @RequestParam(required = false) String level,
                                               @RequestParam(defaultValue = "1") long page,
                                               @RequestParam(defaultValue = "8") long size) {
        return Result.ok(memberService.page(keyword, level, page, size));
    }

    @PatchMapping("/{id}/status")
    public Result<MemberVO> toggleStatus(@PathVariable Long id) {
        MemberVO vo = memberService.toggleStatus(id);
        return Result.ok(vo, "正常".equals(vo.getStatus()) ? "已恢复正常" : "已禁用");
    }
}
