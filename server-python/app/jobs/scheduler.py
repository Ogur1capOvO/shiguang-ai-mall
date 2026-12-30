"""进程内定时任务：超时关单 + 幂等记录清理。

随应用进程启动（lifespan 内创建 asyncio 任务），单次失败只记日志不退出；
后续接入 Redis / ARQ 时可把 tick 原样迁到独立 worker，无需改业务代码。
"""

import asyncio
import logging
from datetime import datetime, timedelta

from sqlalchemy import delete

from app.core.config import settings
from app.db.models.idempotency import Idempotency
from app.db.session import SessionLocal
from app.modules.order import service as order_service

logger = logging.getLogger("mall.jobs")

IDEMPOTENCY_KEEP_HOURS = 24


def tick() -> tuple[int, int]:
    """执行一次任务，返回（关闭订单数，清理幂等记录数）。"""
    with SessionLocal() as db:
        closed = order_service.close_expired(db)
        cutoff = datetime.now() - timedelta(hours=IDEMPOTENCY_KEEP_HOURS)
        purged = (
            db.execute(delete(Idempotency).where(Idempotency.created_at < cutoff)).rowcount or 0
        )
        db.commit()
    if closed or purged:
        logger.info("[job] 关闭超时订单 %s 笔，清理幂等记录 %s 条", closed, purged)
    return closed, purged


async def run_forever() -> None:
    """按配置间隔循环执行。"""
    interval = max(10, settings.job_interval_seconds)
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:  # 定时任务异常不能拖垮服务
            logger.exception("[job] 定时任务执行失败")
        await asyncio.sleep(interval)
