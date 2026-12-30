"""Kafka 订单事件消费者：后台线程消费，eventId 幂等 + 退避重试 + 死信队列。

- 幂等：复用 sp_idempotency（scope="mq"），重复投递不重复生效；
- 重试：进程内指数退避（1s / 3s / 9s，可配置），耗尽后转 DLQ；
- 死信：投递到 KAFKA_TOPIC_DLQ 并标记已处理，避免重复副作用；
- 未配置 Kafka 时不启动线程，测试与 CI 无需 Broker。
"""

import json
import logging
import threading
import time
from datetime import datetime
from typing import Any

from sqlalchemy.exc import IntegrityError

from app.core import eventbus
from app.core.config import settings
from app.db.models.idempotency import Idempotency
from app.db.session import SessionLocal

logger = logging.getLogger("mall.consumer")

MQ_SCOPE = "mq"
HANDLED_TYPES = ("order.created", "order.paid", "order.closed")

_stop = threading.Event()
_thread: threading.Thread | None = None


def start() -> None:
    """按配置启动消费线程（幂等调用）。"""
    global _thread
    if not settings.kafka_bootstrap_servers.strip():
        logger.info("[consumer] 未配置 Kafka，订单事件消费者不启动")
        return
    if _thread is not None and _thread.is_alive():
        return
    _stop.clear()
    _thread = threading.Thread(target=_run, name="kafka-order-consumer", daemon=True)
    _thread.start()


def stop() -> None:
    """停止消费线程并等待其退出。"""
    global _thread
    _stop.set()
    if _thread is not None:
        _thread.join(timeout=5)
        _thread = None


def handle(event: dict[str, Any]) -> bool:
    """处理单条事件：重复 eventId 返回 False；失败重试后仍失败则转死信。"""
    event_id = str(event.get("eventId") or "")
    event_type = str(event.get("type") or "")
    if not event_id or not event_type:
        raise ValueError("事件缺少 eventId 或 type")
    if not _claim(event_id, event_type):
        logger.info("[consumer] 重复事件已跳过：%s eventId=%s", event_type, event_id)
        return False

    try:
        _dispatch_with_retry(event_type, event.get("payload") or {})
    except Exception as exc:  # noqa: BLE001 - 重试耗尽，统一转死信
        _release(event_id)
        delivered = _publish_dlq(event, exc)
        _claim(event_id, f"{event_type}#dlq")
        if delivered:
            logger.error("[consumer] 事件进入死信：%s eventId=%s（%s）", event_type, event_id, exc)
        else:
            logger.critical(
                "[consumer] 死信投递失败，事件已丢弃需人工补偿：%s eventId=%s（%s）",
                event_type,
                event_id,
                exc,
            )
        return False
    return True


def _dispatch_with_retry(event_type: str, payload: dict[str, Any]) -> None:
    """指数退避重试：1 + KAFKA_MAX_RETRIES 次，逐步放大等待。"""
    total = max(1, settings.kafka_max_retries + 1)
    for attempt in range(1, total + 1):
        try:
            _dispatch(event_type, payload)
            return
        except Exception as exc:  # noqa: BLE001 - 需要记录后重试
            if attempt >= total:
                raise
            wait = settings.kafka_retry_backoff_seconds * (3 ** (attempt - 1))
            logger.warning(
                "[consumer] 第 %s/%s 次处理失败，%.1fs 后重试：%s", attempt, total, wait, exc
            )
            if wait > 0:
                time.sleep(wait)


def _dispatch(event_type: str, payload: dict[str, Any]) -> None:
    """按事件类型执行业务；orderNo 缺失视为脏事件，抛错进入重试/死信。"""
    order_no = str(payload.get("orderNo") or "")
    if event_type in HANDLED_TYPES and not order_no:
        raise ValueError(f"{event_type} 缺少 orderNo")

    if event_type == "order.created":
        # 当前仅记录事件，尚未接入发券、积分和通知
        logger.info("[consumer] 新订单已接收：%s", order_no)
    elif event_type == "order.paid":
        logger.info("[consumer] 订单已支付：%s", order_no)
    elif event_type == "order.closed":
        logger.info("[consumer] 订单已关闭：%s（%s）", order_no, payload.get("reason"))
    else:
        logger.warning("[consumer] 未知事件类型：%s", event_type)


def _publish_dlq(event: dict[str, Any], exc: Exception) -> bool:
    """投递死信：保留原事件并附加失败原因、尝试次数与时间。"""
    dead = {
        **event,
        "_failure": {
            "reason": str(exc)[:300],
            "attempts": settings.kafka_max_retries + 1,
            "failedAt": datetime.now().isoformat(timespec="seconds"),
        },
    }
    payload = event.get("payload") or {}
    return eventbus.send(
        settings.kafka_topic_dlq,
        dead,
        key=str(payload.get("orderNo") or "") or None,
        label="dlq",
    )


def _claim(event_id: str, event_type: str) -> bool:
    """抢占幂等记录：唯一键冲突说明该事件已处理过。"""
    with SessionLocal() as db:
        db.add(
            Idempotency(
                scope=MQ_SCOPE,
                key=event_id[:64],
                account_id=0,
                payload={"type": event_type},
            )
        )
        try:
            db.commit()
            return True
        except IntegrityError:
            db.rollback()
            return False


def _release(event_id: str) -> None:
    """释放幂等占用，允许重试与后续重放；失败不影响主流程。"""
    with SessionLocal() as db:
        row = db.query(Idempotency).filter_by(scope=MQ_SCOPE, key=event_id[:64]).first()
        if row is not None:
            db.delete(row)
            db.commit()


def _run() -> None:
    """消费循环：poll → handle → 提交位点。"""
    from confluent_kafka import Consumer

    consumer = Consumer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": settings.kafka_consumer_group,
            "client.id": "shiguang-mall-order-worker",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        }
    )
    consumer.subscribe([settings.kafka_topic_order_events])
    logger.info(
        "[consumer] 已订阅 %s，消费组 %s",
        settings.kafka_topic_order_events,
        settings.kafka_consumer_group,
    )
    try:
        while not _stop.is_set():
            message = consumer.poll(0.5)
            if message is None:
                continue
            if message.error():
                logger.warning("[consumer] 拉取异常：%s", message.error())
                continue
            try:
                raw = message.value()
                if raw is not None:
                    handle(json.loads(raw.decode("utf-8")))
            except Exception:  # 坏消息/基础设施异常都不能阻塞消费组
                logger.exception("[consumer] 事件处理异常，已跳过")
            consumer.commit(message=message, asynchronous=False)
    finally:
        consumer.close()
        logger.info("[consumer] 消费者已退出")
