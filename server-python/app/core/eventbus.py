"""领域事件总线（Kafka）：业务只调用 publish，Broker 不可用时静默降级。

设计要点：
- 未配置 `KAFKA_BOOTSTRAP_SERVERS` 时整体关闭，测试与 CI 无需 Kafka；
- 事件信封含 `eventId`，消费端据此幂等；
- 发送失败只告警，绝不回滚或拖慢下单、支付主流程。
"""

import json
import logging
import uuid
from datetime import datetime
from typing import Any

from app.core.config import settings

logger = logging.getLogger("mall.eventbus")

_producer: Any | None = None
_disabled_logged = False


def enabled() -> bool:
    """是否配置了 Kafka 地址。"""
    return bool(settings.kafka_bootstrap_servers.strip())


def build_event(event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    """构造事件信封：eventId 供消费端幂等，occurredAt 便于排查时序。"""
    return {
        "eventId": uuid.uuid4().hex,
        "type": event_type,
        "occurredAt": datetime.now().isoformat(timespec="seconds"),
        "payload": payload,
    }


def publish(event_type: str, payload: dict[str, Any], key: str | None = None) -> bool:
    """发送订单事件；返回是否成功投递（关闭或失败均为 False）。

    key 传订单号，保证同一订单的事件进同一分区、消费有序。
    """
    return send(
        settings.kafka_topic_order_events,
        build_event(event_type, payload),
        key,
        label=event_type,
    )


def send(topic: str, event: dict[str, Any], key: str | None = None, label: str = "") -> bool:
    """发送已构造好的事件到指定 topic（死信投递复用同一 producer）。"""
    global _disabled_logged
    if not enabled():
        if not _disabled_logged:
            logger.info("[eventbus] 未配置 KAFKA_BOOTSTRAP_SERVERS，事件总线关闭（走同步逻辑）")
            _disabled_logged = True
        return False

    producer = _get_producer()
    if producer is None:
        return False

    try:
        producer.produce(
            topic,
            key=(key or "").encode("utf-8"),
            value=json.dumps(event, ensure_ascii=False, default=str).encode("utf-8"),
        )
        if producer.flush(1.0):
            logger.warning(
                "[eventbus] 事件未在 1s 内送达：%s → %s key=%s", label or topic, topic, key
            )
            return False
        return True
    except Exception as exc:  # 事件失败不影响业务主流程
        logger.warning("[eventbus] 事件发送失败：%s key=%s（%s）", label or topic, key, exc)
        return False


def reset() -> None:
    """释放并重置 producer 单例（供测试与优雅停机使用）。"""
    global _producer, _disabled_logged
    if _producer is not None:
        try:
            _producer.flush(2.0)
        except Exception:  # noqa: BLE001 - 停机阶段忽略残留错误
            pass
    _producer = None
    _disabled_logged = False


def _get_producer() -> Any | None:
    """懒创建 producer；客户端缺失或配置非法时返回 None。"""
    global _producer
    if _producer is not None:
        return _producer
    try:
        from confluent_kafka import Producer

        _producer = Producer(
            {
                "bootstrap.servers": settings.kafka_bootstrap_servers,
                "client.id": "shiguang-mall-api",
                "acks": "all",
                "enable.idempotence": True,
                "socket.timeout.ms": 3000,
                "message.timeout.ms": 3000,
            }
        )
    except Exception as exc:  # noqa: BLE001 - 未安装客户端时降级
        logger.warning("[eventbus] Kafka producer 初始化失败，事件总线降级：%s", exc)
        return None
    return _producer
