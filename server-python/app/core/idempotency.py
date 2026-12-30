"""写接口幂等：同一 Idempotency-Key 只执行一次，重复请求回放首次响应。

实现要点：
- 先抢占 (scope, key) 唯一记录再执行动作，靠数据库唯一索引兜住并发；
- 动作成功才落 payload，失败整单回滚，允许客户端用同一 key 重试；
- 并发重复请求命中「处理中」返回 409，而不是再下一单。
"""

from collections.abc import Callable
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.db.models.idempotency import Idempotency

MAX_KEY_LENGTH = 64


def run(
    db: Session, *, scope: str, account_id: int, key: str | None, action: Callable[[], Any]
) -> Any:
    """执行动作并缓存结果；未传 key 时退化为普通调用。"""
    normalized = (key or "").strip()[:MAX_KEY_LENGTH]
    if not normalized:
        return action()

    existing = _find(db, scope, normalized)
    if existing is not None and existing.payload is not None:
        return existing.payload

    record = Idempotency(scope=scope, key=normalized, account_id=account_id)
    db.add(record)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        replay = _find(db, scope, normalized)
        if replay is not None and replay.payload is not None:
            return replay.payload
        raise BizError("同一请求正在处理中，请稍后重试", 409) from None

    try:
        result = action()
    except Exception:
        db.rollback()
        raise

    record.payload = jsonable_encoder(result)
    db.commit()
    return record.payload


def _find(db: Session, scope: str, key: str) -> Idempotency | None:
    return db.scalar(
        select(Idempotency).where(Idempotency.scope == scope, Idempotency.key == key).limit(1)
    )
