package com.shiguang.mall.modules.account.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.shiguang.mall.modules.account.entity.Account;
import org.apache.ibatis.annotations.Mapper;

/**
 * 账号 Mapper（MyBatis-Plus 提供基础 CRUD，复杂查询写在 XML 或 @Select）
 */
@Mapper
public interface AccountMapper extends BaseMapper<Account> {
}
