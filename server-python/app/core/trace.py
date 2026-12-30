"""请求链路追踪：request-id 生成与透传、访问日志、管理端写操作审计。"""

import asyncio
import contextvars
import logging
import re
import time
import uuid
from contextlib import suppress

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.security import parse_token

REQUEST_ID_HEADER = "X-Request-Id"
AUDIT_PATH_PREFIX = "/api/admin"
SAFE_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

logger = logging.getLogger("mall.access")

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")
account_id_var: contextvars.ContextVar[int | None] = contextvars.ContextVar(
    "account_id", default=None
)


def current_request_id() -> str:
    """取当前请求的 request-id（非请求上下文返回 `-`）。"""
    return request_id_var.get()


def current_account_id() -> int | None:
    """取当前请求解析出的账号 id（未登录为 None）。"""
    return account_id_var.get()


def _account_from_header(authorization: str | None) -> int | None:
    """仅用于日志/审计：从 Bearer 票据解析账号 id，票据无效返回 None。"""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    claims = parse_token(authorization[7:])
    if not claims:
        return None
    try:
        return int(str(claims.get("sub")))
    except (TypeError, ValueError):
        return None


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else ""


def write_audit(
    request_id: str,
    account_id: int | None,
    method: str,
    path: str,
    status: int,
    ip: str,
    cost_ms: int,
) -> None:
    """落审计表；任何异常只记日志，绝不影响业务响应。"""
    try:
        from app.db.models.audit import AuditLog
        from app.db.session import SessionLocal

        with SessionLocal() as db:
            db.add(
                AuditLog(
                    request_id=request_id,
                    account_id=account_id,
                    method=method,
                    path=path,
                    status=status,
                    ip=ip,
                    cost_ms=cost_ms,
                )
            )
            db.commit()
    except Exception as exc:  # noqa: BLE001 - 审计失败不阻断主流程
        logger.warning("审计日志写入失败：%s", exc)


class TraceMiddleware(BaseHTTPMiddleware):
    """最外层中间件：生成 request-id、输出访问日志、记录后台写操作。"""

    async def dispatch(self, request: Request, call_next) -> Response:
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = incoming if SAFE_REQUEST_ID.match(incoming) else uuid.uuid4().hex
        request_token = request_id_var.set(request_id)
        account_token = account_id_var.set(
            _account_from_header(request.headers.get("authorization"))
        )
        started = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers[REQUEST_ID_HEADER] = request_id
            return response
        finally:
            cost_ms = int((time.perf_counter() - started) * 1000)
            account_id = account_id_var.get()
            ip = _client_ip(request)
            logger.info(
                "%s %s %s",
                request.method,
                request.url.path,
                status,
                extra={
                    "event": "access",
                    "method": request.method,
                    "path": request.url.path,
                    "status": status,
                    "cost_ms": cost_ms,
                    "account_id": account_id,
                    "client_ip": ip,
                },
            )
            if request.method in WRITE_METHODS and request.url.path.startswith(AUDIT_PATH_PREFIX):
                with suppress(Exception):
                    await asyncio.to_thread(
                        write_audit,
                        request_id,
                        account_id,
                        request.method,
                        request.url.path,
                        status,
                        ip,
                        cost_ms,
                    )
            account_id_var.reset(account_token)
            request_id_var.reset(request_token)
