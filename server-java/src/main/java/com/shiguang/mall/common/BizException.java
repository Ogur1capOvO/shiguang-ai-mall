package com.shiguang.mall.common;

import lombok.Getter;

/**
 * 业务异常：message 直接展示给用户，code 与 HTTP 状态码一致
 */
@Getter
public class BizException extends RuntimeException {

    private final int code;

    public BizException(String message) {
        this(400, message);
    }

    public BizException(int code, String message) {
        super(message);
        this.code = code;
    }
}
