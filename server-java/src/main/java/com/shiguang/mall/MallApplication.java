package com.shiguang.mall;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

/**
 * 拾光市集后端服务入口
 *
 * 分层约定（后续加业务模块照这个来）：
 *   modules/{模块}/controller  → 只做参数校验 + 调 service
 *   modules/{模块}/service     → 业务逻辑（接口 + impl）
 *   modules/{模块}/mapper     → MyBatis-Plus BaseMapper
 *   modules/{模块}/entity     → 与表一一对应的实体
 *   modules/{模块}/dto        → 出入参对象，不直接把 entity 返回给前端
 */
@SpringBootApplication
@ConfigurationPropertiesScan
@MapperScan("com.shiguang.mall.modules.**.mapper")
public class MallApplication {

    public static void main(String[] args) {
        SpringApplication.run(MallApplication.class, args);
    }
}
