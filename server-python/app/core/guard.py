"""商城读缓存与写接口限流中间件。

- GET `/api/shop/home`、`/api/shop/filters` 走缓存（TTL 可配），响应头带 `X-Cache` 便于验证；
- 任意写请求成功后清空 `shop:` 前缀，保证后台改完商品/分类立即生效；
- 登录、注册、下单按客户端 IP 固定窗口限流，超限返回 429。
"""

import logging

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core import cache
from app.core.config import settings

logger = logging.getLogger("mall.guard")

# 仅缓存与库存无关的聚合接口；商品列表/详情随库存变化，缓存需专门的失效策略，放到后续迭代
CACHE_PREFIXES = ("/api/shop/home", "/api/shop/filters")
LOGIN_PATHS = {
    "/api/auth/login",
    "/api/auth/admin/login",
    "/api/auth/user/login",
    "/api/auth/register",
}
ORDER_PATH = "/api/app/orders"
CACHE_NAMESPACE = "shop:"


class ShopGuardMiddleware(BaseHTTPMiddleware):
    """缓存 + 限流 + 写后失效。"""

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        if request.method == "GET" and path.startswith(CACHE_PREFIXES):
            return await self._cached(request, call_next)

        limited = self._guard(request)
        if limited is not None:
            return limited

        response = await call_next(request)
        if request.method not in ("GET", "HEAD", "OPTIONS") and response.status_code < 400:
            cache.clear_prefix(CACHE_NAMESPACE)
        return response

    async def _cached(self, request: Request, call_next):
        """命中直接返回；未命中回源并写入缓存。"""
        key = f"{CACHE_NAMESPACE}{request.url.path}?{request.url.query}"
        cached = cache.get(key)
        if cached is not None:
            return Response(
                content=cached, media_type="application/json", headers={"X-Cache": "HIT"}
            )

        response = await call_next(request)
        if response.status_code != 200:
            return response
        body = b"".join([chunk async for chunk in response.body_iterator])
        cache.set(key, body.decode("utf-8"), settings.cache_ttl_seconds)
        return Response(content=body, media_type="application/json", headers={"X-Cache": "MISS"})

    def _guard(self, request: Request) -> Response | None:
        """写接口限流，超限返回 429。"""
        if request.method != "POST":
            return None
        path = request.url.path
        ip = client_ip(request)
        if path in LOGIN_PATHS:
            if not cache.allow("login", ip, settings.login_limit_per_minute):
                return _too_many()
        elif path == ORDER_PATH and not cache.allow("order", ip, settings.order_limit_per_minute):
            return _too_many()
        return None


def client_ip(request: Request) -> str:
    """取真实客户端 IP，兼容 Nginx 转发。"""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _too_many() -> Response:
    return Response(
        content='{"code":429,"message":"请求过于频繁，请稍后再试","data":null}',
        status_code=429,
        media_type="application/json",
    )
