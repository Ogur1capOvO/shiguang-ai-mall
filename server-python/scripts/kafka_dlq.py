"""死信队列查看与重放：`uv run python scripts/kafka_dlq.py [选项]`。

- 默认只**列出**死信，不发送任何消息；
- `--send` 才会把死信重放回主 topic；
- 重放会生成新的 `eventId`（避免被消费端幂等记录拦下），并在事件里保留
  `replayedFrom` 指向原 eventId，便于追溯；
- 支持按 `--event-id` / `--order-no` 过滤，`--limit` 控制单次处理条数。

示例：
```
uv run python scripts/kafka_dlq.py
uv run python scripts/kafka_dlq.py --send --limit 10
uv run python scripts/kafka_dlq.py --send --event-id 2c0e375b061946b1a0d6955a024cf6bd
```
"""

import argparse
import json
import sys
import time
import uuid
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from confluent_kafka import Consumer, Producer  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.eventbus import build_event  # noqa: E402

FETCH_TIMEOUT_SECONDS = 15


def parse_args() -> argparse.Namespace:
    """命令行参数：默认 dry-run，必须显式 --send 才重放。"""
    parser = argparse.ArgumentParser(description="查看 / 重放 Kafka 订单死信")
    parser.add_argument("--send", action="store_true", help="真正重放（默认只列出）")
    parser.add_argument("--event-id", default="", help="只处理指定 eventId")
    parser.add_argument("--order-no", default="", help="只处理指定订单号")
    parser.add_argument("--limit", type=int, default=100, help="最多处理条数，默认 100")
    parser.add_argument(
        "--check", action="store_true", help="巡检模式：发现死信返回非 0（用于定时任务/流水线）"
    )
    return parser.parse_args()


def fetch_dead_letters(limit: int) -> list[tuple[str, dict[str, Any]]]:
    """从死信 topic 拉取消息（独立消费组，不提交位点，不影响他人）。"""
    consumer = Consumer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "group.id": f"mall-dlq-inspect-{uuid.uuid4().hex[:8]}",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        }
    )
    consumer.subscribe([settings.kafka_topic_dlq])
    rows: list[tuple[str, dict[str, Any]]] = []
    deadline = time.time() + FETCH_TIMEOUT_SECONDS
    try:
        while time.time() < deadline and len(rows) < limit:
            message = consumer.poll(1.0)
            if message is None:
                continue
            if message.error():
                text = str(message.error())
                if "Unknown topic" in text or "UNKNOWN_TOPIC" in text:
                    print(f"死信 topic {settings.kafka_topic_dlq} 不存在或尚无消息")
                    return []
                continue
            raw = message.value()
            if raw is None:
                continue
            key = (message.key() or b"").decode("utf-8")
            rows.append((key, json.loads(raw.decode("utf-8"))))
    finally:
        consumer.close()
    return rows


def matches(event: dict[str, Any], args: argparse.Namespace) -> bool:
    """按 eventId / 订单号过滤。"""
    if args.event_id and str(event.get("eventId")) != args.event_id:
        return False
    if args.order_no:
        payload = event.get("payload") or {}
        if str(payload.get("orderNo")) != args.order_no:
            return False
    return True


def replay(rows: list[tuple[str, dict[str, Any]]]) -> int:
    """重放：换新 eventId，剥掉 _failure，保留 replayedFrom 便于追溯。"""
    producer = Producer(
        {
            "bootstrap.servers": settings.kafka_bootstrap_servers,
            "client.id": "shiguang-mall-dlq-replayer",
            "acks": "all",
            "enable.idempotence": True,
        }
    )
    sent = 0
    for key, event in rows:
        original_id = event.get("eventId")
        event_type = str(event.get("type") or "")
        if not event_type:
            print(f"跳过缺少 type 的死信：eventId={original_id}")
            continue
        fresh = build_event(event_type, event.get("payload") or {})
        fresh["replayedFrom"] = original_id
        producer.produce(
            settings.kafka_topic_order_events,
            key=key.encode("utf-8") if key else None,
            value=json.dumps(fresh, ensure_ascii=False, default=str).encode("utf-8"),
        )
        sent += 1
        print(f"已重放 {event_type}：{original_id} → {fresh['eventId']}（key={key or '-'}）")
    producer.flush(5)
    return sent


def main() -> int:
    """入口：列出过滤后的死信；--send 时执行重放。"""
    args = parse_args()
    if not settings.kafka_bootstrap_servers.strip():
        print("未配置 KAFKA_BOOTSTRAP_SERVERS，无法访问死信队列")
        return 1

    rows = [row for row in fetch_dead_letters(args.limit) if matches(row[1], args)]
    if not rows:
        print("没有匹配的死信")
        return 0

    print(f"共 {len(rows)} 条死信：")
    for key, event in rows:
        failure = event.get("_failure") or {}
        payload = event.get("payload") or {}
        print(
            f"- eventId={event.get('eventId')} type={event.get('type')} "
            f"orderNo={payload.get('orderNo') or '-'} key={key or '-'} "
            f"reason={failure.get('reason') or '-'} failedAt={failure.get('failedAt') or '-'}"
        )

    if not args.send and not args.check:
        print("\n以上为预览，未发送。确认后加 --send 执行重放。")
        return 0
    if args.check:
        print("\n巡检模式：存在未处理死信，返回非 0。")
        return 1

    sent = replay(rows)
    print(f"\n重放完成：{sent} 条已投递到 {settings.kafka_topic_order_events}")
    return 0 if sent == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
