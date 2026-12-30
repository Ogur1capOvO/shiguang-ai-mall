"""票据吊销名单：登出/续期后旧票据立即失效，名单随票据过期自动清理。"""

import time

from app.core import cache
from app.core.config import settings

REVOKED_PREFIX = "revoked:jti:"


def revoke(jti: str, expires_at: float | None) -> None:
    """把 jti 写入吊销名单，TTL 取票据剩余有效期（已过期给 1 秒兜底）。"""
    ttl = int(expires_at - time.time()) if expires_at else settings.jwt_ttl
    cache.set(f"{REVOKED_PREFIX}{jti}", "1", max(ttl, 1))


def is_revoked(jti: str) -> bool:
    """判断 jti 是否已吊销。"""
    return cache.get(f"{REVOKED_PREFIX}{jti}") is not None
