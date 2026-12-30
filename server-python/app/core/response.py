"""统一响应体：与前端约定的 {code, message, data}。"""

from typing import Any


def ok(data: Any = None, message: str = "ok") -> dict[str, Any]:
    """成功响应，code 固定为 0。"""
    return {"code": 0, "message": message, "data": data}


def fail(code: int, message: str) -> dict[str, Any]:
    """失败响应，code 与 HTTP 状态码一致。"""
    return {"code": code, "message": message, "data": None}
