package com.shiguang.mall.common;

import lombok.Data;

/**
 * 统一响应体：与前端约定的 { code, message, data }
 * code = 0 表示成功，非 0 与 HTTP 状态码保持一致
 */
@Data
public class Result<T> {

    private int code;
    private String message;
    private T data;

    public static <T> Result<T> ok(T data) {
        return build(0, "ok", data);
    }

    public static <T> Result<T> ok(T data, String message) {
        return build(0, message, data);
    }

    public static <T> Result<T> fail(int code, String message) {
        return build(code, message, null);
    }

    private static <T> Result<T> build(int code, String message, T data) {
        Result<T> r = new Result<>();
        r.code = code;
        r.message = message;
        r.data = data;
        return r;
    }
}
