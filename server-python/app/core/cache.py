"""缓存与限流后端：配置了 REDIS_URL 走 Redis，否则降级为进程内实现。

降级策略保证单机开发与测试无需外部依赖；生产配置 Redis 后多副本共享缓存与限流计数。
"""

import logging
import threading
import time
from collections import defaultdict
from typing import Any

from app.core.config import settings

logger = logging.getLogger("mall.cache")

_MEMORY: dict[str, tuple[float, str]] = {}
_WINDOWS: dict[str, list[float]] = defaultdict(list)
_LOCK = threading.Lock()
_backend: Any = None
_probed = False


def _redis() -> Any:
    """懒探测 Redis（只探测一次），不可用时返回 None 走内存。"""
    global _backend, _probed
    if _probed:
        return _backend
    _probed = True
    if not settings.redis_url:
        _backend = None
        return None
    try:
        import redis

        client = redis.Redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_timeout=0.5,
            socket_connect_timeout=0.5,
        )
        client.ping()
        _backend = client
        logger.info("[cache] 已连接 Redis")
    except Exception as exc:  # 连接失败即降级，不影响主流程
        logger.warning("[cache] Redis 不可用（%s），降级为进程内缓存", exc)
        _backend = None
    return _backend


def get(key: str) -> str | None:
    """读缓存；未命中返回 None。"""
    client = _redis()
    if client is not None:
        try:
            return client.get(key)
        except Exception as exc:
            logger.warning("[cache] Redis 读取失败：%s", exc)
    with _LOCK:
        item = _MEMORY.get(key)
        if item is None:
            return None
        expire_at, value = item
        if expire_at < time.time():
            _MEMORY.pop(key, None)
            return None
        return value


def set(key: str, value: str, ttl: int) -> None:
    """写缓存，ttl <= 0 视为不缓存。"""
    if ttl <= 0:
        return
    client = _redis()
    if client is not None:
        try:
            client.set(key, value, ex=ttl)
            return
        except Exception as exc:
            logger.warning("[cache] Redis 写入失败：%s", exc)
    with _LOCK:
        _MEMORY[key] = (time.time() + ttl, value)


def clear_prefix(prefix: str) -> int:
    """按前缀清理（缓存失效），返回清理条数。"""
    client = _redis()
    if client is not None:
        try:
            keys = list(client.scan_iter(f"{prefix}*", count=200))
            if keys:
                return int(client.delete(*keys))
            return 0
        except Exception as exc:
            logger.warning("[cache] Redis 清理失败：%s", exc)
    with _LOCK:
        stale = [key for key in _MEMORY if key.startswith(prefix)]
        for key in stale:
            _MEMORY.pop(key, None)
        return len(stale)


def allow(scope: str, identity: str, limit: int, window: int = 60) -> bool:
    """固定窗口限流：返回 False 表示超限。limit <= 0 不限制。"""
    if limit <= 0:
        return True
    key = f"rl:{scope}:{identity}"
    client = _redis()
    if client is not None:
        try:
            count = client.incr(key)
            if count == 1:
                client.expire(key, window)
            return int(count) <= limit
        except Exception as exc:
            logger.warning("[cache] Redis 限流失败：%s", exc)

    now = time.time()
    with _LOCK:
        stamps = [stamp for stamp in _WINDOWS[key] if stamp > now - window]
        if len(stamps) >= limit:
            _WINDOWS[key] = stamps
            return False
        stamps.append(now)
        _WINDOWS[key] = stamps
        return True


def reset_local() -> None:
    """清空进程内缓存与限流状态（测试用）。"""
    with _LOCK:
        _MEMORY.clear()
        _WINDOWS.clear()
