"""业务异常与全局异常处理：把异常收敛成统一响应。"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.response import fail

logger = logging.getLogger("mall")


class BizError(Exception):
    """业务异常：message 直接展示给用户，code 与 HTTP 状态码一致。"""

    def __init__(self, message: str, code: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _json(code: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=code, content=fail(code, message))


def register_error_handlers(app: FastAPI) -> None:
    """注册异常处理器。"""

    @app.exception_handler(BizError)
    async def handle_biz(_: Request, exc: BizError) -> JSONResponse:
        return _json(exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        messages = []
        for error in exc.errors():
            field = str(error.get("loc", ["参数"])[-1])
            ctx = error.get("ctx") or {}
            if error.get("type") == "missing":
                messages.append(f"{field} 不能为空")
                continue
            messages.append(str(ctx.get("message") or error.get("msg") or f"{field} 不合法"))
        return _json(400, "；".join(messages) if messages else "参数不合法")

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        if exc.status_code == 404:
            return _json(404, f"接口不存在：{request.url.path}")
        detail: Any = exc.detail if isinstance(exc.detail, str) else "请求失败"
        return _json(exc.status_code, detail)

    @app.exception_handler(Exception)
    async def handle_other(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("未捕获异常 %s %s", request.method, request.url.path, exc_info=exc)
        return _json(500, "服务器内部错误")
