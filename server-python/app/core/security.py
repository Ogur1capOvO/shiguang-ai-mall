"""JWT 票据与密码哈希（HS256 + bcrypt），行为与原 Java 版一致。"""

import base64
import binascii
import time
import uuid
from typing import Any

import bcrypt
import jwt

from app.core.config import settings


def _secret_key() -> bytes:
    """解析密钥：优先 Base64，解码后不足 32 字节直接报错。"""
    raw = settings.jwt_secret
    if not raw:
        raise RuntimeError("未配置 JWT_SECRET，请在 .env 或环境变量中设置")
    try:
        key = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError):
        key = raw.encode("utf-8")
    if len(key) < 32:
        raise RuntimeError("JWT_SECRET 解码后至少需要 32 字节")
    return key


def hash_password(raw_password: str) -> str:
    """bcrypt 哈希（与 Spring BCryptPasswordEncoder 兼容，可直接校验旧库哈希）。"""
    return bcrypt.hashpw(raw_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(raw_password: str, hashed: str) -> bool:
    """校验密码，哈希格式异常时按不匹配处理。"""
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(raw_password.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_token(account_id: int, account: str, role: str) -> str:
    """签发 HS256 票据，有效期取 JWT_TTL；jti 用于登出/续期吊销。

    老票据没有 jti，解析后按「未吊销」处理，保证升级时已登录用户不掉线。
    """
    now = int(time.time())
    payload = {
        "sub": str(account_id),
        "account": account,
        "role": role,
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": now + settings.jwt_ttl,
    }
    return jwt.encode(payload, _secret_key(), algorithm="HS256")


def parse_token(token: str) -> dict[str, Any] | None:
    """解析票据，签名错误 / 过期 / 格式错误统一返回 None。"""
    try:
        return jwt.decode(token, _secret_key(), algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
