"""CI 死信链路自检：脏事件 → 死信 → 重放 → 主 topic 校验。

用法：`KAFKA_BOOTSTRAP_SERVERS=127.0.0.1:9092 uv run python scripts/kafka_dlq_check.py`

不启动常驻消费者，直接调用 `app.jobs.consumer.handle`，因此只需要 Broker + 数据库。
CI 中把 `KAFKA_MAX_RETRIES=0` 可跳过退避等待（只验证链路，不验证等待时长）。
任一步失败返回非 0，供流水线阻断合并。
"""

import json
import sys
import time
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from confluent_kafka import Consumer, Producer  # noqa: E402
from confluent_kafka.admin import AdminClient, NewTopic  # noqa: E402
from sqlalchemy import delete  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.eventbus import build_event  # noqa: E402
from app.db.models.idempotency import Idempotency  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.jobs import consumer as worker  # noqa: E402
from scripts.kafka_dlq import replay  # noqa: E402

FETCH_TIMEOUT_SECONDS = 20


def ensure_topics() -> None:
    """显式建主 topic 与死信 topic（CI Broker 可能关闭自动建 topic）。"""
    admin = AdminClient({"bootstrap.servers": settings.kafka_bootstrap_servers})
    topics = [
        NewTopic(settings.kafka_topic_order_events, num_partitions=3, replication_factor=1),
        NewTopic(settings.kafka_topic_dlq, num_partitions=1, replication_factor=1),
    ]
    futures = admin.create_topics(topics)
    for name, future in futures.items():
        try:
            future.result(timeout=10)
            print(f"已创建 topic：{name}")
        except Exception as exc:  # 已存在时忽略
            if "TOPIC_ALREADY_EXISTS" in str(exc) or "already exists" in str(exc):
                continue
            raise


def produce(topic: str, event: dict[str, Any], key: str | None = None) -> None:
    """投递一条消息并等待确认。"""
    producer = Producer({"bootstrap.servers": settings.kafka_bootstrap_servers, "acks": "all"})
    producer.produce(
        topic,
        key=key.encode("utf-8") if key else None,
        value=json.dumps(event, ensure_ascii=False).encode("utf-8"),
    )
    if producer.flush(10):
        raise RuntimeError(f"消息未在 10s 内送达 {topic}")


def fetch_until(topic: str, predicate, timeout: int = FETCH_TIMEOUT_SECONDS) -> dict[str, Any]:
    """从头读取 topic，直到命中 predicate（按 eventId 过滤历史消息）。"""
    consumer = Consumer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": f"mall-dlq-check-{uuid.uuid4().hex[:8]}",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        }
    )
    consumer.subscribe([topic])
    deadline = time.time() + timeout
    try:
        while time.time() < deadline:
            message = consumer.poll(1.0)
            if message is None or message.error():
                continue
            raw = message.value()
            if raw is None:
                continue
            event = json.loads(raw.decode("utf-8"))
            if predicate(event):
                return event
    finally:
        consumer.close()
    raise TimeoutError(f"{topic} 在 {timeout}s 内未等到预期消息")


def cleanup(event_ids: list[str]) -> None:
    """删除本次自检产生的幂等记录，保证脚本可重复执行。"""
    with SessionLocal() as db:
        db.execute(
            delete(Idempotency).where(
                Idempotency.scope == worker.MQ_SCOPE,
                Idempotency.key.in_([item[:64] for item in event_ids]),
            )
        )
        db.commit()


def check_dead_letter() -> str:
    """阶段一：脏事件（缺 orderNo）经 consumer.handle 后应进入死信。"""
    dirty = {"eventId": uuid.uuid4().hex, "type": "order.created", "payload": {}}
    handled = worker.handle(dirty)
    if handled is not False:
        raise AssertionError("脏事件不应被正常处理")

    dead = fetch_until(
        settings.kafka_topic_dlq,
        lambda item: item.get("eventId") == dirty["eventId"],
    )
    failure = dead.get("_failure") or {}
    if "orderNo" not in str(failure.get("reason")):
        raise AssertionError(f"死信失败原因不符合预期：{failure.get('reason')}")
    expected_attempts = settings.kafka_max_retries + 1
    if failure.get("attempts") != expected_attempts:
        raise AssertionError(
            f"死信尝试次数应为 {expected_attempts}，实际 {failure.get('attempts')}"
        )
    print(f"阶段一通过：脏事件进入死信，reason={failure['reason']} attempts={expected_attempts}")
    return dirty["eventId"]


def check_replay() -> list[str]:
    """阶段二：可修复的死信重放后，主 topic 应出现新 eventId 与 replayedFrom。"""
    original = build_event(
        "order.paid", {"orderNo": f"#SGCICHECK{uuid.uuid4().hex[:8]}", "amount": 1.0}
    )
    original["_failure"] = {
        "reason": "CI 自检构造",
        "attempts": 2,
        "failedAt": "2026-01-01T00:00:00",
    }
    produce(settings.kafka_topic_dlq, original, key=original["payload"]["orderNo"])

    sent = replay([(original["payload"]["orderNo"], original)])
    if sent != 1:
        raise AssertionError("重放函数未成功投递")

    replayed = fetch_until(
        settings.kafka_topic_order_events,
        lambda item: item.get("replayedFrom") == original["eventId"],
    )
    if replayed.get("eventId") == original["eventId"]:
        raise AssertionError("重放必须生成新的 eventId")
    if "replayedFrom" not in replayed:
        raise AssertionError("重放事件缺少 replayedFrom")
    print(
        f"阶段二通过：{original['eventId']} → {replayed['eventId']}，"
        f"type={replayed.get('type')}"
    )
    return [original["eventId"], replayed["eventId"]]


def main() -> int:
    """入口：建 topic → 验死信 → 验重放 → 清理幂等记录。"""
    if not settings.kafka_bootstrap_servers.strip():
        print("未配置 KAFKA_BOOTSTRAP_SERVERS，无法执行死信检查")
        return 1
    print(f"Kafka: {settings.kafka_bootstrap_servers}，重试次数 {settings.kafka_max_retries}")
    cleanup_ids: list[str] = []
    try:
        ensure_topics()
        cleanup_ids.append(check_dead_letter())
        cleanup_ids.extend(check_replay())
    finally:
        if cleanup_ids:
            cleanup(cleanup_ids)
    print("死信链路检查通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
