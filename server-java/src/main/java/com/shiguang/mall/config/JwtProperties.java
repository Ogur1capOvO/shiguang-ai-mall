package com.shiguang.mall.config;

import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;

/**
 * jwt 配置（application.yml 里的 mall.jwt.*）
 */
@Data
@ConfigurationProperties(prefix = "mall.jwt")
public class JwtProperties {

    /** Base64 编码的密钥，解码后至少 32 字节（HS256 要求） */
    private String secret;

    /** 票据有效期（秒） */
    private long ttlSeconds = 43200;
}
