package com.shiguang.mall.security;

import com.shiguang.mall.config.JwtProperties;
import io.jsonwebtoken.Claims;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import jakarta.annotation.PostConstruct;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Component;

import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Date;

/**
 * JWT 票据签发与解析（HS256）
 */
@Component
@RequiredArgsConstructor
public class JwtUtil {

    private final JwtProperties properties;
    private SecretKey key;

    @PostConstruct
    void init() {
        byte[] bytes;
        try {
            bytes = Base64.getDecoder().decode(properties.getSecret());
        } catch (IllegalArgumentException e) {
            bytes = properties.getSecret().getBytes(StandardCharsets.UTF_8);
        }
        if (bytes.length < 32) {
            throw new IllegalStateException("mall.jwt.secret 解码后至少需要 32 字节");
        }
        this.key = Keys.hmacShaKeyFor(bytes);
    }

    public String create(Long id, String account, String role) {
        long now = System.currentTimeMillis();
        return Jwts.builder()
                .subject(String.valueOf(id))
                .claim("account", account)
                .claim("role", role)
                .issuedAt(new Date(now))
                .expiration(new Date(now + properties.getTtlSeconds() * 1000))
                .signWith(key)
                .compact();
    }

    /** 解析失败（签名不对 / 过期 / 格式错）返回 null */
    public Claims parse(String token) {
        try {
            return Jwts.parser().verifyWith(key).build().parseSignedClaims(token).getPayload();
        } catch (Exception e) {
            return null;
        }
    }

    public long getTtlSeconds() {
        return properties.getTtlSeconds();
    }
}
