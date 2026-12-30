package com.shiguang.mall.modules.member.service.impl;

import com.baomidou.mybatisplus.core.toolkit.Wrappers;
import com.shiguang.mall.common.BizException;
import com.shiguang.mall.common.PageResponse;
import com.shiguang.mall.modules.account.entity.Account;
import com.shiguang.mall.modules.account.mapper.AccountMapper;
import com.shiguang.mall.modules.member.dto.MemberVO;
import com.shiguang.mall.modules.member.entity.Member;
import com.shiguang.mall.modules.member.mapper.MemberMapper;
import com.shiguang.mall.modules.member.service.MemberService;
import com.shiguang.mall.modules.order.entity.Order;
import com.shiguang.mall.modules.order.mapper.OrderMapper;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
@RequiredArgsConstructor
public class MemberServiceImpl implements MemberService {

    private static final DateTimeFormatter DATE = DateTimeFormatter.ofPattern("yyyy-MM-dd");

    private final AccountMapper accountMapper;
    private final MemberMapper memberMapper;
    private final OrderMapper orderMapper;

    @Override
    public PageResponse<MemberVO> page(String keyword, String level, long pageNo, long size) {
        List<Account> buyers = accountMapper.selectList(Wrappers.<Account>lambdaQuery()
                .eq(Account::getRole, "user")
                .orderByAsc(Account::getId));

        Map<Long, Member> members = new HashMap<>();
        memberMapper.selectList(Wrappers.<Member>lambdaQuery())
                .forEach(m -> members.put(m.getAccountId(), m));

        // 订单聚合：每个账号的订单数与消费额（不含已取消）
        Map<Long, Long> orderCount = new LinkedHashMap<>();
        Map<Long, BigDecimal> spent = new LinkedHashMap<>();
        List<Order> orders = orderMapper.selectList(Wrappers.<Order>lambdaQuery().ne(Order::getStatus, "已取消"));
        for (Order order : orders) {
            Long acc = order.getAccountId();
            if (acc == null) {
                continue;
            }
            orderCount.merge(acc, 1L, Long::sum);
            spent.merge(acc, order.getAmount() == null ? BigDecimal.ZERO : order.getAmount(), BigDecimal::add);
        }

        List<MemberVO> all = new ArrayList<>();
        for (Account account : buyers) {
            MemberVO vo = new MemberVO();
            vo.setId(account.getId());
            vo.setAccountId(account.getId());
            vo.setName(account.getName());
            vo.setPhone(account.getPhone());
            vo.setAvatar(account.getName() == null || account.getName().isBlank()
                    ? "买" : account.getName().substring(0, 1));
            Member member = members.get(account.getId());
            vo.setLevel(member == null ? "普通会员" : member.getLevel());
            vo.setGrowth(member == null ? 0 : member.getGrowth());
            vo.setStatus(account.getStatus());
            vo.setOrderCount(orderCount.getOrDefault(account.getId(), 0L));
            vo.setSpent(spent.getOrDefault(account.getId(), BigDecimal.ZERO));
            vo.setCreatedAt(account.getCreatedAt() == null ? "" : account.getCreatedAt().format(DATE));
            all.add(vo);
        }

        // 关键词 / 等级筛选
        List<MemberVO> filtered = all.stream()
                .filter(m -> !StringUtils.hasText(keyword)
                        || (m.getName() != null && m.getName().contains(keyword.trim()))
                        || (m.getPhone() != null && m.getPhone().contains(keyword.trim())))
                .filter(m -> !StringUtils.hasText(level) || level.equals(m.getLevel()))
                .sorted(Comparator.comparing(MemberVO::getSpent).reversed())
                .toList();

        long total = filtered.size();
        int from = (int) Math.min(total, Math.max(0, (Math.max(1, pageNo) - 1) * size));
        int to = (int) Math.min(total, from + size);
        List<MemberVO> pageList = from >= to ? List.of() : filtered.subList(from, to);

        var pageResult = new com.shiguang.mall.common.PageResult<MemberVO>();
        pageResult.setList(pageList);
        pageResult.setTotal(total);
        pageResult.setPage(Math.max(1, pageNo));
        pageResult.setSize(Math.max(1, size));
        pageResult.setPages(Math.max(1, (long) Math.ceil(total / (double) Math.max(1, size))));

        Map<String, Long> summary = new LinkedHashMap<>();
        summary.put("total", (long) all.size());
        summary.put("disabled", all.stream().filter(m -> "已禁用".equals(m.getStatus())).count());
        summary.put("spent", all.stream().map(MemberVO::getSpent)
                .reduce(BigDecimal.ZERO, BigDecimal::add).longValue());
        return PageResponse.of(pageResult, summary);
    }

    @Override
    @Transactional
    public MemberVO toggleStatus(Long accountId) {
        Account account = accountMapper.selectById(accountId);
        if (account == null || !"user".equals(account.getRole())) {
            throw new BizException(404, "会员不存在");
        }
        account.setStatus("正常".equals(account.getStatus()) ? "已禁用" : "正常");
        account.setUpdatedAt(LocalDateTime.now());
        accountMapper.updateById(account);

        Member member = memberMapper.selectOne(Wrappers.<Member>lambdaQuery()
                .eq(Member::getAccountId, accountId).last("LIMIT 1"));
        MemberVO vo = new MemberVO();
        vo.setId(account.getId());
        vo.setAccountId(account.getId());
        vo.setName(account.getName());
        vo.setPhone(account.getPhone());
        vo.setStatus(account.getStatus());
        vo.setLevel(member == null ? "普通会员" : member.getLevel());
        vo.setGrowth(member == null ? 0 : member.getGrowth());
        return vo;
    }
}
